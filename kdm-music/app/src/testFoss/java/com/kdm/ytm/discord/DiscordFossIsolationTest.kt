package com.kdm.ytm.discord

import com.google.common.truth.Truth.assertThat
import org.junit.Test

class DiscordFossIsolationTest {
    @Test
    fun `foss classpath excludes functional Discord implementation`() {
        val forbiddenClasses = listOf(
            "com.kdm.ytm.discord.DiscordTokenStore",
            "com.kdm.ytm.discord.DiscordAuthTokens",
            "com.kdm.ytm.discord.DiscordPlaybackSource",
            "com.kdm.ytm.discord.DiscordPresenceCoordinator",
            "com.kdm.ytm.discord.KizzyDiscordPresenceTransport",
            "com.kdm.ytm.discord.KizzyGatewayProtocol",
        )

        forbiddenClasses.forEach { className ->
            assertThat(runCatching { Class.forName(className) }.isFailure).isTrue()
        }
    }

    @Test
    fun `foss runtime reports Discord unavailable`() {
        assertThat(DiscordPresenceRuntime.settingsState.value.isAvailable).isFalse()
        assertThat(DiscordPresenceRuntime.settingsState.value.isEnabled).isFalse()
        assertThat(DiscordPresenceRuntime.settingsState.value.summary)
            .isEqualTo(DiscordSettingsSummary.UNAVAILABLE)
    }
}
