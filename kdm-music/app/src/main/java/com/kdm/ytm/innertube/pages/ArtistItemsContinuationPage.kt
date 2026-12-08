package com.kdm.ytm.innertube.pages

import com.kdm.ytm.innertube.models.YTItem

data class ArtistItemsContinuationPage(
    val items: List<YTItem>,
    val continuation: String?,
)
