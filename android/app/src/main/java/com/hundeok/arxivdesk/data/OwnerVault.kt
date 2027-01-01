package com.hundeok.arxivdesk.data

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

internal class OwnerVault(context: Context) {
    private val prefs = context.getSharedPreferences("arxiv_desk_owner_vault", Context.MODE_PRIVATE)
    private val alias = "desk.owner.v1"

    private fun key(): SecretKey {
        val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (store.getKey(alias, null) as? SecretKey)?.let { return it }
        val spec = KeyGenParameterSpec.Builder(alias,
            KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
            .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
            .setKeySize(256).build()
        return KeyGenerator.getInstance("AES", "AndroidKeyStore").run {
            init(spec)
            generateKey()
        }
    }

    // Replace the legacy value and persist the sealed token in one transaction.
    fun save(token: String) {
        val edit = prefs.edit().remove("github_pat")
        if (token.isBlank()) {
            edit.remove("sealed_v1")
        } else {
            val cipher = Cipher.getInstance("AES/GCM/NoPadding")
            cipher.init(Cipher.ENCRYPT_MODE, key())
            check(cipher.iv.size == 12)
            val bytes = cipher.iv + cipher.doFinal(token.toByteArray())
            edit.putString("sealed_v1", Base64.encodeToString(bytes, Base64.NO_WRAP))
        }
        check(edit.commit())
    }

    fun read(): String {
        prefs.getString("github_pat", null)?.let { save(it) }
        val blob = prefs.getString("sealed_v1", null) ?: return ""
        val bytes = Base64.decode(blob, Base64.NO_WRAP)
        require(bytes.size >= 28)
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.DECRYPT_MODE, key(), GCMParameterSpec(128, bytes, 0, 12))
        return cipher.doFinal(bytes, 12, bytes.size - 12).decodeToString()
    }
}
