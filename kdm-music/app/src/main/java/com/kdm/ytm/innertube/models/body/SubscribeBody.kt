package com.kdm.ytm.innertube.models.body

import com.kdm.ytm.innertube.models.Context
import kotlinx.serialization.Serializable

@Serializable
data class SubscribeBody(
    val channelIds: List<String>,
    val context: Context,
)
