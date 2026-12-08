package com.kdm.ytm.innertube.pages

import com.kdm.ytm.innertube.models.SongItem

data class PlaylistContinuationPage(
    val songs: List<SongItem>,
    val continuation: String?,
)
