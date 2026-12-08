package com.kdm.ytm.ui.screens.settings.index

import com.kdm.ytm.ui.components.settings.SettingEntry
import com.kdm.ytm.ui.components.settings.SettingsDestination
import com.kdm.ytm.ui.screens.equalizer.EqualizerIndex

/** Every option in Settings, in the order the pages show them. */
internal object SettingsIndex {
    /** Pages that only make sense for video, which KDM Music does not have. */
    private val videoPages =
        setOf(
            SettingsDestination.HOME,
            SettingsDestination.TASTE,
            SettingsDestination.HIDDEN_CONTENT,
            SettingsDestination.FAVOURITE_ARTISTS,
            SettingsDestination.DISCOVER_CHANNELS,
            SettingsDestination.QUALITY,
            SettingsDestination.TOPICS,
            SettingsDestination.PROFILES,
            SettingsDestination.SYNC,
            SettingsDestination.DIAGNOSTICS,
            SettingsDestination.WIDGETS,
            SettingsDestination.WELLBEING,
            SettingsDestination.LOCAL_MEDIA,
            SettingsDestination.CONTENT,
            SettingsDestination.INTEGRATIONS,
        )

    /** Keys whose row is about watching rather than listening. */
    private val videoKeys =
        listOf("shorts", "video", "caption", "subtitle", "pip", "picture_in_picture", "popup", "quality", "related_", "dearrow", "sponsor", "muted", "live_")

    private fun SettingEntry.isMusicOnly(): Boolean =
        destination !in videoPages && videoKeys.none { key.contains(it, ignoreCase = true) }

    val all: List<SettingEntry> by lazy {
        (DestinationIndex.all +
            AppearanceIndex.all +
            ThemeIndex.all +
            CustomThemeIndex.all +
            FontIndex.all +
            NavigationBarIndex.all +
            DateTimeIndex.all +
            PlayerAppearanceIndex.all +
            LanguageRegionIndex.all +
            PlaybackIndex.all +
            EqualizerIndex.all +
            BufferIndex.all +
            ContentIndex.all +
            MusicHomeIndex.all +
            LibrarySectionsIndex.all +
            IntegrationsIndex.all +
            ScrobblingIndex.all +
            ProfilesIndex.all +
            BackupIndex.all +
            DownloadsIndex.all +
            LocalMediaIndex.all +
            NotificationsIndex.all +
            NetworkIndex.all +
            HistoryIndex.all +
            WellbeingIndex.all +
            SecurityIndex.all +
            WidgetsIndex.all +
            DiagnosticsIndex.all +
            AboutIndex.all).filter { it.isMusicOnly() }
    }
}
