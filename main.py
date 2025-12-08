import sys
import os
import shutil
import atexit
import shutil
from PyQt6.QtWidgets import (
    QApplication, QWidget, QPushButton, QListWidget,
    QVBoxLayout, QFileDialog, QMessageBox, QLabel
)
from PyQt6.QtCore import QThread, pyqtSignal, Qt
from dotenv import load_dotenv
import backend 

UPLOAD_DIR = "uploads"
OUTPUT_DIR = "processed_ics" 
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)

#worker thread (prevents i/o blocking)
class SyllabusWorker(QThread):

    finished = pyqtSignal(str) 
    error = pyqtSignal(str)   
    
    def __init__(self, pdf_path):
        super().__init__()
        self.pdf_path = pdf_path

    def run(self):
        """This code runs in a separate thread."""
        try:
            # read pdf
            text = backend.readPDF(self.pdf_path)
            if not text:
                self.error.emit("Could not read PDF text")
                return

            # Query gemini
            json_response = backend.extractDatesQuery(text)
            print(f"Received from gemini: {json_response}")
            
            # create ics
            # Generate a unique output filename based on the input
            base_name = os.path.basename(self.pdf_path).replace('.pdf', '.ics')
            output_path = os.path.join(OUTPUT_DIR, base_name)
            
            success = backend.icsFactory(json_response, output_path)
            
            if success == 0:
                self.finished.emit(output_path)
            else:
                self.error.emit("Failed to generate ICS file from API response")
                
        except Exception as e:
            self.error.emit(str(e))

#main gui
class FileApp(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Syllabus to Calendar Agent")
        self.resize(400, 300)

        #state to track processed files: { "filename.pdf": "path/to/file.ics" }
        self.processed_files = {} 

        #layouts
        layout = QVBoxLayout()

        self.status_label = QLabel("Ready")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        self.upload_btn = QPushButton("Upload Syllabus (PDF Only)")
        self.upload_btn.clicked.connect(self.upload_file)

        self.list_widget = QListWidget()

        self.download_btn = QPushButton("Download .ics files")
        self.download_btn.clicked.connect(self.download_file)
        self.download_btn.setEnabled(False) # Disabled until we select a processed file

        # Add widgets
        layout.addWidget(self.status_label)
        layout.addWidget(self.upload_btn)
        layout.addWidget(self.list_widget)
        layout.addWidget(self.download_btn)
        self.setLayout(layout)

        # Selection change handler
        self.list_widget.currentItemChanged.connect(self.toggle_download_btn)

    def upload_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select Syllabus", "", "PDF Files (*.pdf)")
        if not path:
            return

        # Save local copy
        fname = os.path.basename(path)
        local_path = os.path.join(UPLOAD_DIR, fname)
        shutil.copy(path, local_path)

        # UI Updates
        self.upload_btn.setEnabled(False)
        self.status_label.setText(f"Processing {fname} with Gemini... (This may take a moment)")
        
        #--Start Threading--
        self.worker = SyllabusWorker(local_path)
        self.worker.finished.connect(self.on_processing_finished)
        self.worker.error.connect(self.on_processing_error)
        self.worker.start()

    def on_processing_finished(self, ics_path):
        """Called when the worker thread succeeds"""
        ics_filename = os.path.basename(ics_path)
        
        # Update internal dictionary
        display_name = f"{ics_filename}"
        self.processed_files[display_name] = ics_path
        
        # Update UI
        self.list_widget.addItem(display_name)
        self.status_label.setText("Processing Complete!")
        self.upload_btn.setEnabled(True)
        QMessageBox.information(self, "Success", "Calendar file generated successfully!")

    def on_processing_error(self, err_msg):
        """Called when the worker thread fails"""
        self.status_label.setText("Error occurred.")
        self.upload_btn.setEnabled(True)
        QMessageBox.critical(self, "Processing Error", err_msg)

    def toggle_download_btn(self, current, previous):
        """Enable download only if an item is selected"""
        self.download_btn.setEnabled(current is not None)

    def download_file(self):
        item = self.list_widget.currentItem()
        if not item:
            return

        # Retrieve the actual path from our dictionary
        display_name = item.text()
        source_path = self.processed_files.get(display_name)

        if not source_path or not os.path.exists(source_path):
            QMessageBox.warning(self, "Error", "File not found on disk.")
            return

        # Ask user where to save the .ics file
        dest_dir = QFileDialog.getExistingDirectory(self, "Select Destination Folder")
        if not dest_dir:
            return

        fname = os.path.basename(source_path)
        shutil.copy(source_path, os.path.join(dest_dir, fname))
        QMessageBox.information(self, "Done", f"Saved {fname} to {dest_dir}")

#Clear upload and ics cache on close
def cleanup_cache():
    shutil.rmtree("uploads", ignore_errors=True)
    shutil.rmtree("processed_ics", ignore_errors=True)
    print("Temporary cache cleared")

atexit.register(cleanup_cache)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = FileApp()
    window.show()
    sys.exit(app.exec())