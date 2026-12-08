package com.kdm.ytm.ui.screens.settings.downloads

import dagger.hilt.android.lifecycle.HiltViewModel
import com.kdm.ytm.data.local.MediaCacheSizes
import com.kdm.ytm.data.local.PlayerPreferences
import com.kdm.ytm.data.repository.MediaCacheRepository
import com.kdm.ytm.data.repository.MediaCacheType
import com.kdm.ytm.data.repository.MediaCacheUsage
import com.kdm.ytm.ui.screens.settings.SettingsViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import javax.inject.Inject

/** The Cache group of Downloads: what each cache holds, its size limit, and clearing it. */
@HiltViewModel
class DownloadCacheViewModel
    @Inject
    constructor(
        private val preferences: PlayerPreferences,
        private val repository: MediaCacheRepository,
    ) : SettingsViewModel() {
        val videoLimitMb = preferences.mediaCacheSizeMb.asState(MediaCacheSizes.DEFAULT_MEDIA_MB)
        val songLimitMb = preferences.musicCacheSizeMb.asState(MediaCacheSizes.DEFAULT_MEDIA_MB)
        val artworkLimitMb = preferences.artworkCacheSizeMb.asState(MediaCacheSizes.ARTWORK_AUTOMATIC_MB)

        private val measured = MutableStateFlow<MediaCacheUsage?>(null)

        /** Null until the page has measured the caches once. */
        val usage: StateFlow<MediaCacheUsage?> = measured.asStateFlow()

        /** Measured each time the page opens; nothing polls while it is open. */
        fun measure() = write { measured.value = repository.usage() }

        fun clear(type: MediaCacheType) =
            write {
                repository.clear(type)
                measured.value = repository.usage()
            }

        fun setLimit(
            type: MediaCacheType,
            megabytes: Int,
        ) = write {
            when (type) {
                MediaCacheType.VIDEOS -> preferences.setMediaCacheSizeMb(megabytes)
                MediaCacheType.SONGS -> preferences.setMusicCacheSizeMb(megabytes)
                MediaCacheType.ARTWORK -> preferences.setArtworkCacheSizeMb(megabytes)
                MediaCacheType.OTHER -> Unit
            }
        }
    }
