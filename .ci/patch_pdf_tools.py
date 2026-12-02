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

# PDF operations use the Activity's existing lifecycle-aware IO coroutine pattern.
pdf_ops = '''    private fun mergePdfs(uris: List<Uri>) {
        lifecycleScope.launch {
            isBusy = true
            showMessage("جارٍ دمج ملفات PDF…")
            val result = withContext(Dispatchers.IO) { runCatching {
                writeExportFile("merged_document", "pdf") { output -> PdfToolkit.merge(this@MainActivity, uris, output) }
            } }
            isBusy = false
            result.onSuccess { refreshFiles(); showMessage("تم دمج ملفات PDF بنجاح"); offerExport(it, "application/pdf") }
                .onFailure { showMessage("تعذر دمج ملفات PDF: ${it.message ?: "تحقق من الملفات"}") }
        }
    }

    private fun rotatePdf(uri: Uri) {
        lifecycleScope.launch {
            isBusy = true
            showMessage("جارٍ تدوير صفحات PDF…")
            val result = withContext(Dispatchers.IO) { runCatching {
                writeExportFile("rotated_document", "pdf") { output -> PdfToolkit.rotateAllPages(this@MainActivity, uri, output) }
            } }
            isBusy = false
            result.onSuccess { refreshFiles(); showMessage("تم تدوير المستند وحفظ نسخة جديدة"); offerExport(it, "application/pdf") }
                .onFailure { showMessage("تعذر تدوير PDF: ${it.message ?: "تحقق من الملف"}") }
        }
    }

    private fun splitPdf(uri: Uri) {
        lifecycleScope.launch {
            isBusy = true
            showMessage("جارٍ تقسيم PDF إلى صفحات…")
            val result = withContext(Dispatchers.IO) { runCatching {
                PdfToolkit.splitIntoPages(this@MainActivity, uri) { pageNumber, pageDocument ->
                    writeExportFile("pdf_page_$pageNumber", "pdf") { output -> pageDocument.save(output) }
                }.also { check(it.isNotEmpty()) { "لم يتم إنشاء صفحات" } }
            } }
            isBusy = false
            result.onSuccess { files -> refreshFiles(); showMessage("تم تقسيم الملف إلى ${files.size} صفحات وحفظها في ملفاتي"); files.firstOrNull()?.let { offerExport(it, "application/pdf") } }
                .onFailure { showMessage("تعذر تقسيم PDF: ${it.message ?: "تحقق من الملف"}") }
        }
    }

    private fun extractPdfText(uri: Uri) {
        lifecycleScope.launch {
            isBusy = true
            showMessage("جارٍ استخراج النص القابل للتحديد…")
            val result = withContext(Dispatchers.IO) { runCatching {
                val extracted = PdfToolkit.extractText(this@MainActivity, uri).trim()
                check(extracted.isNotEmpty()) { "لم نعثر على نص قابل للتحديد؛ المستند المصوّر يحتاج OCR" }
                writeExportFile("pdf_text", "txt") { output -> output.writeText(extracted, Charsets.UTF_8) }
            } }
            isBusy = false
            result.onSuccess { refreshFiles(); showMessage("تم استخراج النص وحفظه"); offerExport(it, "text/plain") }
                .onFailure { showMessage("تعذر استخراج النص: ${it.message ?: "تحقق من الملف"}") }
        }
    }
'''
marker = '    private fun makePdfFromImages(uris: List<Uri>) {'
if text.count(marker) != 1:
    raise SystemExit("PDF operations: expected one makePdfFromImages insertion point, found " + str(text.count(marker)))
text = text.replace(marker, pdf_ops + chr(10) + chr(10) + marker, 1)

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
