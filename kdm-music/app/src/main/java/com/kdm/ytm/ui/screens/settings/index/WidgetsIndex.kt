package com.kdm.ytm.ui.screens.settings.index

import com.kdm.ytm.R
import com.kdm.ytm.ui.components.settings.SettingEntry
import com.kdm.ytm.ui.components.settings.SettingsDestination
import com.kdm.ytm.widget.core.FlowWidgetEntry
import com.kdm.ytm.widget.core.FlowWidgets

internal object WidgetsIndex {
    fun entryFor(widget: FlowWidgetEntry) =
        SettingEntry(
            key = "widgets.${widget.id}",
            title = widget.label,
            summary = widget.description,
            section = R.string.settings_widgets_add_header,
            keywords = R.string.settings_keywords_widgets,
            destination = SettingsDestination.WIDGETS,
        )

    val all = FlowWidgets.catalog.map(::entryFor)
}
