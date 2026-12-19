package com.detec.game.update

import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageInstaller
import android.os.Handler
import android.os.Looper
import com.detec.game.BuildConfig
import org.json.JSONObject
import java.io.File
import java.net.HttpURLConnection
import java.net.URL

/**
 * Checks GitHub Releases for a newer build and installs it.
 *
 * CI publishes every build of the main branch as a release tagged `build-<N>`
 * with the APK attached; N is the app's versionCode. Because the repository is
 * private, GitHub needs a personal access token (read access to the repo's
 * contents) to see the releases. It is entered once in the debug menu.
 */
object Updater {
    data class Release(val buildNumber: Int, val name: String, val notes: String, val apkApiUrl: String?, val apkSize: Long)

    sealed class Result {
        data class UpToDate(val latest: Int) : Result()
        data class Available(val release: Release) : Result()
        data class Error(val message: String) : Result()
    }

    private val main = Handler(Looper.getMainLooper())

    fun token(ctx: Context): String =
        ctx.getSharedPreferences("updater", Context.MODE_PRIVATE).getString("token", "") ?: ""

    fun setToken(ctx: Context, t: String) =
        ctx.getSharedPreferences("updater", Context.MODE_PRIVATE).edit().putString("token", t.trim()).apply()

    private fun open(url: String, token: String, accept: String): HttpURLConnection =
        (URL(url).openConnection() as HttpURLConnection).apply {
            connectTimeout = 15000; readTimeout = 30000
            instanceFollowRedirects = false
            setRequestProperty("Accept", accept)
            setRequestProperty("X-GitHub-Api-Version", "2022-11-28")
            setRequestProperty("User-Agent", "Detec-Updater")
            if (token.isNotEmpty()) setRequestProperty("Authorization", "Bearer $token")
        }

    fun check(ctx: Context, done: (Result) -> Unit) {
        val token = token(ctx)
        Thread {
            val result = try {
                val c = open("https://api.github.com/repos/${BuildConfig.UPDATE_REPO}/releases/latest", token,
                    "application/vnd.github+json")
                when (val code = c.responseCode) {
                    200 -> {
                        val j = JSONObject(c.inputStream.bufferedReader().readText())
                        val tag = j.optString("tag_name")
                        val n = tag.substringAfterLast('-').toIntOrNull() ?: 0
                        var apk: String? = null; var size = 0L
                        val assets = j.optJSONArray("assets")
                        if (assets != null) for (i in 0 until assets.length()) {
                            val a = assets.getJSONObject(i)
                            if (a.optString("name").endsWith(".apk")) { apk = a.optString("url"); size = a.optLong("size") }
                        }
                        val rel = Release(n, j.optString("name", tag), j.optString("body", ""), apk, size)
                        if (n > BuildConfig.VERSION_CODE) Result.Available(rel) else Result.UpToDate(n)
                    }
                    404 -> Result.Error(
                        if (token.isEmpty()) "No releases visible. The repo is private, so add a GitHub token below."
                        else "No releases found yet (or the token can't read this repo).")
                    401, 403 -> Result.Error("GitHub refused the token (HTTP $code).")
                    else -> Result.Error("GitHub answered HTTP $code.")
                }
            } catch (e: Exception) {
                Result.Error("Network error: ${e.message}")
            }
            main.post { done(result) }
        }.start()
    }

    /** Downloads the APK and hands it to Android's installer. */
    fun downloadAndInstall(ctx: Context, release: Release, progress: (String) -> Unit) {
        val url = release.apkApiUrl ?: return progress("This release has no APK attached.")
        val token = token(ctx)
        val app = ctx.applicationContext
        Thread {
            try {
                var c = open(url, token, "application/octet-stream")
                var hops = 0
                while (c.responseCode in 300..399 && hops++ < 5) {
                    // Asset downloads redirect to a signed storage URL; don't send the token there.
                    val loc = c.getHeaderField("Location")
                    c = open(loc, "", "application/octet-stream")
                }
                if (c.responseCode != 200) throw IllegalStateException("Download failed: HTTP ${c.responseCode}")
                val file = File(app.cacheDir, "update.apk")
                val total = release.apkSize.takeIf { it > 0 } ?: c.contentLengthLong
                c.inputStream.use { input ->
                    file.outputStream().use { out ->
                        val buf = ByteArray(64 * 1024); var read = 0L; var lastPct = -1
                        while (true) {
                            val n = input.read(buf); if (n < 0) break
                            out.write(buf, 0, n); read += n
                            if (total > 0) {
                                val pct = (read * 100 / total).toInt()
                                if (pct != lastPct && pct % 5 == 0) { lastPct = pct; main.post { progress("Downloading… $pct%") } }
                            }
                        }
                    }
                }
                main.post { progress("Installing…") }
                install(app, file)
            } catch (e: Exception) {
                main.post { progress("Update failed: ${e.message}") }
            }
        }.start()
    }

    private fun install(ctx: Context, apk: File) {
        val installer = ctx.packageManager.packageInstaller
        val params = PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL)
        val id = installer.createSession(params)
        installer.openSession(id).use { s ->
            s.openWrite("detec.apk", 0, apk.length()).use { out ->
                apk.inputStream().use { it.copyTo(out) }
                s.fsync(out)
            }
            val intent = Intent(ctx, InstallResultReceiver::class.java)
            val pi = PendingIntent.getBroadcast(ctx, id, intent,
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_MUTABLE)
            s.commit(pi.intentSender)
        }
    }
}
