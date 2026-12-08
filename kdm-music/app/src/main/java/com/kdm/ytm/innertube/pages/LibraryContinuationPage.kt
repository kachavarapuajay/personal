package com.kdm.ytm.innertube.pages

import com.kdm.ytm.innertube.models.YTItem

data class LibraryContinuationPage(
    val items: List<YTItem>,
    val continuation: String?,
)
