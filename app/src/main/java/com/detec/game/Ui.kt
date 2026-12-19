package com.detec.game

import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.util.TypedValue
import android.view.View
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView

/** Small helpers for building the tool dialogs in code. */
fun Context.dp(v: Int) = TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v.toFloat(), resources.displayMetrics).toInt()

fun Context.vbox(padding: Int = 16) = LinearLayout(this).apply {
    orientation = LinearLayout.VERTICAL
    setPadding(dp(padding), dp(padding / 2), dp(padding), dp(padding / 2))
}

fun Context.hbox() = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }

fun Context.header(t: String) = TextView(this).apply {
    text = t; textSize = 13f; setTypeface(typeface, Typeface.BOLD)
    setTextColor(Color.rgb(216, 170, 90)); setPadding(0, dp(14), 0, dp(4))
    isAllCaps = true
}

fun Context.label(t: String, size: Float = 15f) = TextView(this).apply { text = t; textSize = size }

fun Context.button(t: String, onClick: (View) -> Unit) = Button(this).apply {
    text = t; isAllCaps = false; setOnClickListener(onClick)
}

val wrapW get() = LinearLayout.LayoutParams(LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT)
fun weighted(w: Float = 1f) = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, w)
