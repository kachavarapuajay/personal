package com.kdm.ytm.player.sabr

import com.google.common.truth.Truth.assertThat
import com.kdm.ytm.player.sabr.core.SabrSessionState
import com.kdm.ytm.player.sabr.proto.SabrContextSendingPolicy
import com.kdm.ytm.player.sabr.proto.SabrContextUpdate
import com.kdm.ytm.utils.protobuf.ProtobufWriter
import org.junit.Test

class SabrContextPolicyTest {
    @Test
    fun `packed context policy activates stops and discards types`() {
        val encoded = ProtobufWriter.encode {
            writeBytes(1, byteArrayOf(2, 3))
            writeInt32(2, 2)
            writeBytes(3, byteArrayOf(4))
        }
        val state = SabrSessionState().apply {
            updateFromContextUpdate(SabrContextUpdate(type = 2, value = byteArrayOf(2)))
            updateFromContextUpdate(SabrContextUpdate(type = 3, value = byteArrayOf(3)))
            updateFromContextUpdate(SabrContextUpdate(type = 4, value = byteArrayOf(4)))
        }

        state.updateFromContextSendingPolicy(SabrContextSendingPolicy.decode(encoded))

        assertThat(state.activeSabrContexts().map { it.type }).containsExactly(3)
        assertThat(state.unsentSabrContextTypes()).containsExactly(2)
    }
}
