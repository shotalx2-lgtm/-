package com.ma3ak.app.util

import android.content.Context
import android.net.Uri
import com.tom_roush.pdfbox.android.PDFBoxResourceLoader
import com.tom_roush.pdfbox.pdmodel.PDDocument
import com.tom_roush.pdfbox.text.PDFTextStripper
import java.io.File
import java.io.FileOutputStream
import java.util.UUID

/**
 * PDF operations run on a worker thread. Originals are copied to temporary cache files
 * and are never modified in place.
 */
object PdfToolkit {
    private const val MAX_INPUT_BYTES = 50L * 1024L * 1024L
    private const val MAX_MERGED_BYTES = 100L * 1024L * 1024L
    private const val MAX_PAGES = 180

    private fun initialize(context: Context) {
        PDFBoxResourceLoader.init(context.applicationContext)
    }

    private fun copyToCache(context: Context, uri: Uri, totalSoFar: Long = 0L): File {
        val temp = File(context.cacheDir, "ma3ak-pdf-${UUID.randomUUID()}.pdf")
        try {
            val input = context.contentResolver.openInputStream(uri) ?: error("تعذر قراءة ملف PDF")
            input.use { source ->
                FileOutputStream(temp).use { target ->
                    val buffer = ByteArray(64 * 1024)
                    var copied = 0L
                    while (true) {
                        val count = source.read(buffer)
                        if (count < 0) break
                        copied += count
                        check(copied <= MAX_INPUT_BYTES) { "الملف أكبر من الحد الآمن للمعالجة (50 ميجابايت)" }
                        check(totalSoFar + copied <= MAX_MERGED_BYTES) { "إجمالي الملفات أكبر من الحد الآمن للدمج" }
                        target.write(buffer, 0, count)
                    }
                    target.fd.sync()
                }
            }
            check(temp.isFile && temp.length() > 0L) { "ملف PDF فارغ أو تالف" }
            return temp
        } catch (error: Throwable) {
            temp.delete()
            throw error
        }
    }

    fun merge(context: Context, uris: List<Uri>, output: File): Int {
        require(uris.size in 2..20) { "اختر من ملفين إلى 20 ملف PDF للدمج" }
        initialize(context)
        val temporaryInputs = mutableListOf<File>()
        PDDocument().use { merged ->
            var pageCount = 0
            var totalBytes = 0L
            try {
                for (uri in uris) {
                    val cached = copyToCache(context, uri, totalBytes)
                    temporaryInputs += cached
                    totalBytes += cached.length()
                    PDDocument.load(cached).use { source ->
                        pageCount += source.numberOfPages
                        check(pageCount <= MAX_PAGES) { "عدد الصفحات أكبر من الحد الآمن (180 صفحة)" }
                        for (pageIndex in 0 until source.numberOfPages) {
                            merged.importPage(source.getPage(pageIndex))
                        }
                    }
                }
                check(pageCount > 0) { "لا توجد صفحات قابلة للدمج" }
                merged.save(output)
                return pageCount
            } finally {
                temporaryInputs.forEach { it.delete() }
            }
        }
    }

    fun rotateAllPages(context: Context, uri: Uri, output: File): Int {
        initialize(context)
        val cached = copyToCache(context, uri)
        try {
            PDDocument.load(cached).use { document ->
                check(document.numberOfPages in 1..MAX_PAGES) { "عدد الصفحات أكبر من الحد الآمن (180 صفحة)" }
                for (index in 0 until document.numberOfPages) {
                    val page = document.getPage(index)
                    page.rotation = (page.rotation + 90) % 360
                }
                document.save(output)
                return document.numberOfPages
            }
        } finally {
            cached.delete()
        }
    }

    fun splitIntoPages(
        context: Context,
        uri: Uri,
        savePage: (pageNumber: Int, document: PDDocument) -> File
    ): List<File> {
        initialize(context)
        val cached = copyToCache(context, uri)
        val outputs = mutableListOf<File>()
        try {
            PDDocument.load(cached).use { source ->
                check(source.numberOfPages in 1..MAX_PAGES) { "عدد الصفحات أكبر من الحد الآمن (180 صفحة)" }
                for (index in 0 until source.numberOfPages) {
                    PDDocument().use { onePage ->
                        onePage.importPage(source.getPage(index))
                        outputs += savePage(index + 1, onePage)
                    }
                }
            }
            return outputs
        } catch (error: Throwable) {
            outputs.forEach { it.delete() }
            throw error
        } finally {
            cached.delete()
        }
    }

    fun extractText(context: Context, uri: Uri): String {
        initialize(context)
        val cached = copyToCache(context, uri)
        try {
            PDDocument.load(cached).use { document ->
                check(document.numberOfPages in 1..MAX_PAGES) { "عدد الصفحات أكبر من الحد الآمن (180 صفحة)" }
                val stripper = PDFTextStripper().apply {
                    sortByPosition = true
                    startPage = 1
                    endPage = document.numberOfPages
                }
                return stripper.getText(document).take(250_000)
            }
        } finally {
            cached.delete()
        }
    }
}
