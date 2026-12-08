package com.kdm.ytm.ui.screens.sync

import android.graphics.Bitmap
import android.graphics.Color
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.relocation.BringIntoViewRequester
import androidx.compose.foundation.relocation.bringIntoViewRequester
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import com.google.zxing.BarcodeFormat
import com.google.zxing.EncodeHintType
import com.google.zxing.qrcode.QRCodeWriter
import com.kdm.ytm.R
import com.kdm.ytm.ui.components.shared.LocalDpadNavigation

private val QrMaxWidthWithRemote = 240.dp

/**
 * Caps a QR code's plate at phone-camera size where a remote drives the page. A full-width square is
 * taller than a TV screen, and TV scrolls a focused button a third of the way down, which pushed the
 * top of the code under the title bar (#2192). Full width elsewhere.
 *
 * With [bringIntoView], the plate also scrolls fully into view when it appears: nothing below the
 * code takes focus, so a remote has no other way to scroll to its bottom on a short TV screen.
 */
@Composable
internal fun Modifier.dpadQrPlate(bringIntoView: Boolean = false): Modifier {
    if (!LocalDpadNavigation.current) return this
    val capped = widthIn(max = QrMaxWidthWithRemote)
    if (!bringIntoView) return capped
    val requester = remember { BringIntoViewRequester() }
    LaunchedEffect(requester) { requester.bringIntoView() }
    return capped.bringIntoViewRequester(requester)
}

/** Renders [text] as a QR code (ZXing, FOSS). */
@Composable
fun QrCodeImage(
    text: String,
    modifier: Modifier = Modifier,
) {
    val bitmap = remember(text) { generateQrBitmap(text, 640) }
    if (bitmap != null) {
        Image(
            bitmap = bitmap.asImageBitmap(),
            contentDescription = stringResource(R.string.sync_qr_content_description),
            modifier = modifier,
        )
    }
}

private fun generateQrBitmap(
    text: String,
    size: Int,
): Bitmap? =
    try {
        // The spec's minimum quiet zone is 4 modules; the code is shown on a dark container in dark
        // theme, so anything less leaves scanners hunting for the finder patterns.
        val hints = mapOf(EncodeHintType.MARGIN to 4)
        val matrix = QRCodeWriter().encode(text, BarcodeFormat.QR_CODE, size, size, hints)
        val pixels = IntArray(size * size)
        for (y in 0 until size) {
            val offset = y * size
            for (x in 0 until size) {
                pixels[offset + x] = if (matrix.get(x, y)) Color.BLACK else Color.WHITE
            }
        }
        Bitmap.createBitmap(size, size, Bitmap.Config.ARGB_8888).apply {
            setPixels(pixels, 0, size, 0, 0, size, size)
        }
    } catch (e: Exception) {
        null
    }
