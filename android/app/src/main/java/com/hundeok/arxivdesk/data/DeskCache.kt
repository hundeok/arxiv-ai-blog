package com.hundeok.arxivdesk.data

import com.hundeok.arxivdesk.model.PaperMetadata
import java.io.File
import java.nio.file.Files
import java.nio.file.StandardCopyOption.*
import kotlinx.serialization.decodeFromString
import kotlinx.serialization.encodeToString

internal object DeskCache {
    private val id = Regex("[A-Za-z0-9_-]+")
    private val filename = Regex("[A-Za-z0-9_-]+[.]md")

    fun valid(rows: List<PaperMetadata>): Boolean =
        rows.isNotEmpty() && rows.all { id.matches(it.id) && filename.matches(it.filename) } &&
            rows.map { it.id }.toSet().size == rows.size

    fun restore(file: File): List<PaperMetadata>? = runCatching {
        ArXivApi.json.decodeFromString<List<PaperMetadata>>(file.readText()).takeIf(::valid)
    }.getOrNull()

    fun save(file: File, rows: List<PaperMetadata>): Boolean =
        valid(rows) && write(file, ArXivApi.json.encodeToString(rows))

    fun write(file: File, text: String): Boolean = runCatching {
        require(text.isNotBlank())
        val tmp = File.createTempFile("desk-", ".tmp", file.parentFile)
        try {
            tmp.writeText(text)
            Files.move(tmp.toPath(), file.toPath(), ATOMIC_MOVE, REPLACE_EXISTING)
        } finally {
            tmp.delete()
        }
    }.isSuccess
}
