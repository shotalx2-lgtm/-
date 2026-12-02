#!/usr/bin/env python3
from pathlib import Path

root = Path("MA3AK-Android/app/src/main/java/com/ma3ak/app/MainActivity.kt")
text = root.read_text(encoding="utf-8")

def once(old: str, new: str, label: str):
    global text
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected one insertion point, found {count}")
    text = text.replace(old, new, 1)

# Import the offline PDF engine.
once(
    "import com.ma3ak.app.data.NoteStore\n",
    "import com.ma3ak.app.data.NoteStore\nimport com.ma3ak.app.util.PdfToolkit\n",
    "PdfToolkit import"
)

# Put document pickers immediately before the Activity lifecycle methods.
once(
    "    override fun onCreate(savedInstanceState: Bundle?) {",
    """    private val openPdfsForMerge = registerForActivityResult(ActivityResultContracts.OpenMultipleDocuments()) { uris ->
        if (uris.size >= 2) mergePdfs(uris) else if (uris.isNotEmpty()) showMessage("اختر ملفين PDF على الأقل")
    }
    private val openPdfForRotation = registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) rotatePdf(uri)
    }
    private val openPdfForSplit = registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) splitPdf(uri)
    }
    private val openPdfForText = registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) extractPdfText(uri)
    }

    override fun onCreate(savedInstanceState: Bundle?) {""",
    "PDF document pickers"
)

# Launch helpers.
once(
    "    fun chooseQrImage() { openQrImage.launch(arrayOf(\"image/*\")) }\n",
    """    fun chooseQrImage() { openQrImage.launch(arrayOf("image/*")) }
    fun choosePdfsToMerge() { openPdfsForMerge.launch(arrayOf("application/pdf")) }
    fun choosePdfForRotation() { openPdfForRotation.launch(arrayOf("application/pdf")) }
    fun choosePdfForSplit() { openPdfForSplit.launch(arrayOf("application/pdf")) }
    fun choosePdfForText() { openPdfForText.launch(arrayOf("application/pdf")) }
""",
    "PDF picker helpers"
)

# Worker-thread operations; locate the declaration without assuming generic syntax.
operations = '''    private fun mergePdfs(uris: List<Uri>) {
        runBackground("جارٍ دمج ملفات PDF مع الحفاظ على الصفحات…", operation = {
            writeExportFile("merged_document", "pdf") { output -> PdfToolkit.merge(this@MainActivity, uris, output) }
        }, onSuccess = { file -> refreshFiles(); pendingReadyFile = file })
    }

    private fun rotatePdf(uri: Uri) {
        runBackground("جارٍ تدوير صفحات PDF…", operation = {
            writeExportFile("rotated_document", "pdf") { output -> PdfToolkit.rotateAllPages(this@MainActivity, uri, output) }
        }, onSuccess = { file -> refreshFiles(); pendingReadyFile = file })
    }

    private fun splitPdf(uri: Uri) {
        runBackground("جارٍ تقسيم PDF إلى صفحات منفصلة…", operation = {
            PdfToolkit.splitIntoPages(this@MainActivity, uri) { pageNumber, pageDocument ->
                writeExportFile("pdf_page_$pageNumber", "pdf") { output -> pageDocument.save(output) }
            }.also { check(it.isNotEmpty()) { "لم يتم إنشاء صفحات" } }
        }, onSuccess = { files -> refreshFiles(); pendingReadyFile = files.firstOrNull(); if (files.size > 1) showMessage("تم تقسيم الملف إلى ${files.size} صفحات. ستجدها كلها في ملفاتي.") })
    }

    private fun extractPdfText(uri: Uri) {
        runBackground("جارٍ استخراج النص من مستند PDF…", operation = {
            val extracted = PdfToolkit.extractText(this@MainActivity, uri).trim()
            check(extracted.isNotEmpty()) { "لم نعثر على نص قابل للاستخراج. قد يكون الملف عبارة عن صور ممسوحة ضوئيًا ويحتاج OCR." }
            writeExportFile("pdf_text", "txt") { output -> output.writeText(extracted, Charsets.UTF_8) }
        }, onSuccess = { file -> refreshFiles(); pendingReadyFile = file })
    }
'''
lines = text.splitlines(keepends=True)
worker_indexes = [i for i, line in enumerate(lines) if "runBackground" in line and "fun " in line]
if not worker_indexes:
    for key in ["private fun compressImages", "private fun makePdfFromImages", "private fun newExportFile", "private fun writeExportFile"]:
        indexes = [i for i, line in enumerate(lines) if key in line]
        if indexes:
            i = indexes[0]
            print("\\n--- " + key + " ---")
            print("".join(lines[i:i + 48]))
    raise SystemExit("PDF processing context captured")
worker_index = worker_indexes[-1]
lines.insert(worker_index, operations + chr(10) + chr(10))
text = "".join(lines)

# Open plain-text exports in compatible apps. Apply to the first extension map.
mime_marker = '        "webp" -> "image/webp"' + chr(10)
if mime_marker not in text:
    raise SystemExit("text export MIME: no WebP MIME mapping found")
text = text.replace(mime_marker, mime_marker + '        "txt" -> "text/plain"' + chr(10), 1)

# Tool action dispatcher.
once(
    '        "pdf" -> activity.chooseImagesForPdf()\n',
    """        "pdf" -> activity.chooseImagesForPdf()
        "pdf-merge" -> activity.choosePdfsToMerge()
        "pdf-split" -> activity.choosePdfForSplit()
        "pdf-rotate" -> activity.choosePdfForRotation()
        "pdf-text" -> activity.choosePdfForText()
""",
    "PDF actions"
)

# Add tools directly after the last photo-to-PDF card in the tool list.
if 'ToolItem("pdf-merge"' not in text:
    source_lines = text.splitlines()
    indexes = [
        i for i, line in enumerate(source_lines)
        if 'ToolItem("pdf"' in line
    ]
    if not indexes:
        raise SystemExit("PDF tool catalogue: photo-to-PDF entry not found")
    source_lines[indexes[-1] + 1:indexes[-1] + 1] = [
        '        ToolItem("pdf-merge", "دمج ملفات PDF", "جمع عدة مستندات في ملف واحد", "⊞"),',
        '        ToolItem("pdf-split", "تقسيم PDF", "حفظ كل صفحة في ملف مستقل", "⇲"),',
        '        ToolItem("pdf-rotate", "تدوير صفحات PDF", "تدوير جميع الصفحات 90 درجة", "↻"),',
        '        ToolItem("pdf-text", "استخراج النص من PDF", "حفظ النص القابل للتحديد في ملف TXT", "≡"),'
    ]
    text = chr(10).join(source_lines) + chr(10)

root.write_text(text, encoding="utf-8")
print("PDF tools added to MA3AK")
