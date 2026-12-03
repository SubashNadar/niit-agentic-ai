import java.io.File;
import java.io.FileWriter;
import java.io.IOException;
import java.util.Scanner;

public class FileOperations {

    public static void main(String[] args) {
        File file = new File("sample.txt");

        // Use try-with-resources for proper resource management
        try (FileWriter writer = new FileWriter(file)) {
            
            // Create file
            if (file.createNewFile()) {
                System.out.println("File created: " + file.getName());
            } else {
                System.out.println("File already exists.");
            }

            // Write to file
            writer.write("Hello, this is a file operation example.");

            // Read file with try-with-resources
            try (Scanner reader = new Scanner(file)) {
                while (reader.hasNextLine()) {
                    String data = reader.nextLine();
                    System.out.println(data);
                }
            }

            // Delete file
            if (file.delete()) {
                System.out.println("File deleted successfully");
            } else {
                System.out.println("Failed to delete file");
            }

        } catch (IOException e) {
            System.out.println("An error occurred");
            e.printStackTrace();
        }
    }
}