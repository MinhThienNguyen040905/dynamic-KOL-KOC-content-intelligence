"""Auditable automatic account associations from reciprocal public-profile evidence."""

import hashlib
import json
import unicodedata
from datetime import datetime, timedelta, timezone

from psycopg.types.json import Jsonb

from kol import creator_profiles
from kol.db import connect
from kol.source_profiles import profile_url, public_avatar_url
from kol.v2_store import summarize

POLICY = "reciprocal-profile-links-name-v1"


def normalized_name(value):
    return "".join(
        c for c in unicodedata.normalize("NFKD", value).casefold().replace("đ", "d") if c.isalnum()
    )


def matching(left, right):
    """This is an automatic association, not a verified real-world identity."""
    a, b = normalized_name(left["display_name"]), normalized_name(right["display_name"])
    return (
        left["source"] != right["source"]
        and len(a) >= 4
        and a == b
        and bool(set(left["links"]) & set(right["aliases"]))
        and bool(set(right["links"]) & set(left["aliases"]))
    )


def save_profile(snapshot):
    facts = {k: v for k, v in snapshot.items() if k != "sha256"}
    if hashlib.sha256(
        json.dumps(facts, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest() != snapshot.get("sha256"):
        raise ValueError("Profile snapshot checksum mismatch")
    source, url = profile_url(snapshot["url"])
    if source != snapshot["source"] or snapshot.get("provider") != "public-profile-v1":
        raise ValueError("Profile provenance mismatch")
    key = creator_profiles.account_key(source, snapshot["creator_id"])
    aliases = sorted({profile_url(u)[1] for u in snapshot["aliases"]})
    if url not in aliases or any(profile_url(u)[0] != source for u in aliases):
        raise ValueError("Profile alias belongs to another platform")
    links = sorted({profile_url(u)[1] for u in snapshot["links"]})
    observed = datetime.fromisoformat(snapshot["observed_at"])
    now = datetime.now(timezone.utc)
    if observed.tzinfo is None or abs((now - observed).total_seconds()) > 3600:
        raise ValueError("Profile snapshot must be a fresh observation")
    with connect() as conn:
        # A handle can be reassigned. Two different native IDs cannot both own
        # the same profile alias in current evidence.
        conn.execute(
            """UPDATE v2_account_profiles SET expires_at=LEAST(expires_at,%s)
            WHERE source=%s AND creator_key<>%s AND aliases ?| %s::text[]""",
            (observed, source, key, aliases),
        )
        conn.execute(
            """INSERT INTO v2_profile_history(snapshot_sha,creator_key,snapshot,observed_at)
            VALUES (%s,%s,%s,%s) ON CONFLICT(snapshot_sha) DO NOTHING""",
            (snapshot["sha256"], key, Jsonb(snapshot), observed),
        )
        conn.execute(
            """INSERT INTO v2_account_profiles
            (creator_key,source,creator_id,url,display_name,aliases,links,snapshot,observed_at,expires_at)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT(creator_key) DO UPDATE SET url=excluded.url,
            display_name=excluded.display_name,aliases=excluded.aliases,links=excluded.links,
            snapshot=excluded.snapshot,observed_at=excluded.observed_at,expires_at=excluded.expires_at
            WHERE v2_account_profiles.observed_at<=excluded.observed_at""",
            (
                key,
                source,
                snapshot["creator_id"],
                url,
                snapshot["display_name"],
                Jsonb(aliases),
                Jsonb(links),
                Jsonb(snapshot),
                observed,
                observed + timedelta(days=7),
            ),
        )
    return key


def reconcile():
    with connect() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(363005)")
        profiles = conn.execute(
            "SELECT * FROM v2_account_profiles WHERE expires_at>now() ORDER BY creator_key"
        ).fetchall()
        desired = {}
        for i, left in enumerate(profiles):
            for right in profiles[i + 1 :]:
                if matching(left, right):
                    pair = (left["creator_key"], right["creator_key"])
                    desired[pair] = {
                        "left_snapshot": left["snapshot"]["sha256"],
                        "right_snapshot": right["snapshot"]["sha256"],
                        "left_to_right": sorted(set(left["links"]) & set(right["aliases"])),
                        "right_to_left": sorted(set(right["links"]) & set(left["aliases"])),
                        "approval": "automatic_association",
                    }
        existing = {
            (r["left_key"], r["right_key"]): r
            for r in conn.execute("SELECT * FROM v2_identity_edges")
        }
        for pair in desired.keys() | existing.keys():
            active = pair in desired
            evidence = desired.get(pair, {"reason": "evidence_missing_changed_or_expired"})
            old = existing.get(pair)
            if old and old["active"] == active and old["evidence"] == evidence:
                continue
            conn.execute(
                """INSERT INTO v2_identity_edges
                (left_key,right_key,active,evidence,policy_version) VALUES (%s,%s,%s,%s,%s)
                ON CONFLICT(left_key,right_key) DO UPDATE SET active=excluded.active,
                evidence=excluded.evidence,policy_version=excluded.policy_version,updated_at=now()""",
                (*pair, active, Jsonb(evidence), POLICY),
            )
            conn.execute(
                """INSERT INTO v2_identity_audit(left_key,right_key,active,evidence,policy_version)
                VALUES (%s,%s,%s,%s,%s)""",
                (*pair, active, Jsonb(evidence), POLICY),
            )
    return len(desired)


def graph():
    with connect() as conn:
        profiles = {r["creator_key"]: r for r in conn.execute("SELECT * FROM v2_account_profiles")}
        edges = conn.execute(
            """SELECT e.* FROM v2_identity_edges e
            JOIN v2_account_profiles a ON a.creator_key=e.left_key
            JOIN v2_account_profiles b ON b.creator_key=e.right_key
            WHERE e.active AND a.expires_at>now() AND b.expires_at>now()"""
        ).fetchall()
    adjacency = {}
    for edge in edges:
        a, b = edge["left_key"], edge["right_key"]
        adjacency.setdefault(a, set()).add(b)
        adjacency.setdefault(b, set()).add(a)
    return profiles, adjacency, edges


def component(key, adjacency):
    found, pending = set(), [key]
    while pending:
        item = pending.pop()
        if item not in found:
            found.add(item)
            pending.extend(adjacency.get(item, set()) - found)
    return sorted(found)


def person_accounts(person_key):
    if not person_key.startswith("p1-"):
        raise ValueError("Invalid person key")
    key = person_key[3:]
    creator_profiles.account_identity(key)
    profiles, adjacency, edges = graph()
    if key not in profiles and not creator_profiles.exists(key):
        raise ValueError("Person not found")
    keys = component(key, adjacency)
    return keys, profiles, [e for e in edges if e["left_key"] in keys]


def person_presentation(keys, profiles, fallback):
    name = fallback
    for key in keys:
        public = profiles.get(key)
        if public and public["display_name"]:
            name = public["display_name"]
            break
    for key in keys:
        public = profiles.get(key)
        if public and (
            avatar := public_avatar_url(public["source"], public["snapshot"].get("avatar_url"))
        ):
            return public["display_name"] or name, avatar
    return name, None


def people(search="", limit=100, offset=0, *, hide_unfollowed=False, source=None):
    # Existing account records are untouched; this is a reversible presentation layer.
    accounts = {r["creator_key"]: r for r in creator_profiles.creators(limit=100000)}
    profiles, adjacency, _ = graph()
    with connect() as conn:
        hidden = creator_profiles.unfollowed_accounts(conn) if hide_unfollowed else set()
        memberships = {
            creator_profiles.account_key(r["source"], r["creator_id"]): set(r["run_ids"])
            for r in conn.execute(
                """SELECT source,creator_id,array_agg(DISTINCT run_id) AS run_ids
                FROM v2_contents GROUP BY source,creator_id"""
            )
        }
    for key, p in profiles.items():
        accounts.setdefault(
            key,
            {
                "creator_key": key,
                "source": p["source"],
                "creator_id": p["creator_id"],
                "total_contents": 0,
                "completed": 0,
                "failed": 0,
                "run_count": 0,
                "last_observed_at": p["observed_at"],
            },
        )
    seen, result = set(), []
    for key in sorted(accounts):
        if key in seen:
            continue
        members = [k for k in component(key, adjacency) if k in accounts]
        seen.update(members)
        if hidden.issuperset(members):
            continue
        if source and not any(accounts[k]["source"] == source and k not in hidden for k in members):
            continue
        anchor = members[0]
        label, avatar = person_presentation(
            members,
            profiles,
            accounts[anchor].get("display_name", accounts[anchor]["creator_id"]),
        )
        if (
            search.casefold()
            not in " ".join(
                [label] + [accounts[k]["creator_id"] + " " + accounts[k]["source"] for k in members]
            ).casefold()
        ):
            continue
        result.append(
            {
                "creator_key": "p1-" + anchor,
                "person_key": "p1-" + anchor,
                "source": " + ".join(sorted({accounts[k]["source"] for k in members})),
                "creator_id": label,
                "display_name": label,
                "avatar_url": avatar,
                "account_count": len(members),
                "total_contents": sum(accounts[k]["total_contents"] for k in members),
                "completed": sum(accounts[k]["completed"] for k in members),
                "failed": sum(accounts[k].get("failed", 0) for k in members),
                "queued": sum(accounts[k].get("queued", 0) for k in members),
                "running": sum(accounts[k].get("running", 0) for k in members),
                "awaiting_sink": sum(accounts[k].get("awaiting_sink", 0) for k in members),
                "last_observed_at": max(accounts[k]["last_observed_at"] for k in members),
                "run_count": len(set().union(*(memberships.get(k, set()) for k in members))),
                "identity_status": "automatic_association"
                if len(members) > 1
                else "single_account",
            }
        )
    result.sort(key=lambda r: (r["last_observed_at"], r["creator_key"]), reverse=True)
    return result[offset : offset + limit]


def profile(person_key, **filters):
    keys, profiles, edges = person_accounts(person_key)
    node_id = filters.pop("node_id", None)
    rows = []
    for key in keys:
        rows.extend(creator_profiles.rows_for_account(key, **filters))
    result = summarize(rows, filters.get("taxonomy_version"), filters.get("model_version"), node_id)
    label, avatar = person_presentation(
        keys,
        profiles,
        creator_profiles.display_name(
            *creator_profiles.account_identity(keys[0]),
            rows[0]["request"]["content"]["url"] if rows else "",
        ),
    )
    sources = sorted({creator_profiles.account_identity(k)[0] for k in keys})
    result.update(
        creator={
            "creator_key": person_key,
            "source": " + ".join(sources),
            "creator_id": label,
            "display_name": label,
            "avatar_url": avatar,
        },
        scope="person_automatic",
        run_ids=sorted({run for r in rows for run in r["run_ids"]}),
        coverage={
            "total_contents": len({r["content_key"] for r in rows}),
            "with_analysis": len(
                {r["content_key"] for r in rows if r["state"] == "completed" and r.get("result")}
            ),
        },
        identity={
            "policy": POLICY,
            "accounts": keys,
            "links": edges,
            "status": "automatic_association" if len(keys) > 1 else "single_account",
        },
    )
    return result


def jobs(person_key, limit=100):
    keys, _, _ = person_accounts(person_key)
    records = [r for key in keys for r in creator_profiles.jobs(key, limit)]
    return sorted(records, key=lambda r: (r["updated_at"], r["job_id"]), reverse=True)[:limit]


def content_detail(person_key, content_key):
    keys, _, _ = person_accounts(person_key)
    for key in keys:
        detail = creator_profiles.content_detail(key, content_key)
        if detail:
            return detail
    return None
