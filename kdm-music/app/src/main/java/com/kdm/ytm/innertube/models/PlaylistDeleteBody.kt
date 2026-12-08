package com.kdm.ytm.innertube.models.body

import com.kdm.ytm.innertube.models.Context
import kotlinx.serialization.Serializable

@Serializable
data class PlaylistDeleteBody(
    val context: Context,
    val playlistId: String
)
