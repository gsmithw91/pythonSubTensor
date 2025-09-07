import pdfplumber
import os
import sys

# Get the directory where this script is located
script_dir = os.path.dirname(os.path.abspath(__file__))
pdf_path = os.path.join(script_dir, "file.pdf")

try:
    with pdfplumber.open(pdf_path) as pdf:
        total_pages = len(pdf.pages)
        print(f"Processing PDF with {total_pages} pages...", file=sys.stderr)
        
        text = ""
        for i, page in enumerate(pdf.pages, 1):
            print(f"Processing page {i}/{total_pages}...", file=sys.stderr)
            try:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
            except Exception as e:
                print(f"Error processing page {i}: {e}", file=sys.stderr)
                continue
        
        # Save to file instead of printing to console
        output_file = os.path.join(script_dir, "extracted_text.txt")
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(text)
        
        print(f"Text extracted successfully! Saved to: {output_file}", file=sys.stderr)
        print(f"Total characters extracted: {len(text)}", file=sys.stderr)

except FileNotFoundError:
    print(f"Error: Could not find PDF file at {pdf_path}", file=sys.stderr)
    sys.exit(1)
except Exception as e:
    print(f"Error processing PDF: {e}", file=sys.stderr)
    sys.exit(1)
