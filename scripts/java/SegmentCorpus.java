import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.io.BufferedWriter;
import vn.pipeline.Annotation;
import vn.pipeline.VnCoreNLP;

/** Preserve one output record per input line, independent of sentence boundaries. */
class SegmentCorpus {
    public static void main(String[] args) throws Exception {
        VnCoreNLP pipeline = new VnCoreNLP(new String[]{"wseg"});
        try (var input = Files.newBufferedReader(Path.of(args[0]), StandardCharsets.UTF_8);
             BufferedWriter output = Files.newBufferedWriter(Path.of(args[1]), StandardCharsets.UTF_8)) {
            String line;
            while ((line = input.readLine()) != null) {
                Annotation annotation = new Annotation(line);
                pipeline.annotate(annotation);
                output.write(annotation.getWordSegmentedText().replace('\n', ' ').replace('\r', ' '));
                output.newLine();
            }
        }
    }
}
