import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ElasticGlassPane {
    id: panel
    signal closeRequested()
    readonly property var customEmojis: _customEmojiRows
    readonly property bool discordEmojisExpanded: _discordEmojisExpanded
    property var _customEmojiRows: []
    property bool _discordEmojisExpanded: false
    property bool _requestedThisExpansion: false
    property bool _completedEmojiRequest: false
    property bool _wasEmojiLoading: false
    property string _emojiAccountKey: ""

    function emojiAccountKey() {
        return backend.tokenConfigured ? String(backend.activeAccountId || "connected") : ""
    }
    function syncDiscordEmojis() {
        const account = emojiAccountKey()
        if (account !== _emojiAccountKey) {
            _discordEmojisExpanded = false
            _requestedThisExpansion = false
            _completedEmojiRequest = false
            _wasEmojiLoading = false
            _emojiAccountKey = account
            emojiGrid.contentY = 0
        }
        const available = backend.availableEmojis
        const rows = backend.tokenConfigured && available && typeof available.filter === "function"
                   ? available.filter(function(item) { return item && item.id && typeof item.url === "string" && item.url.length > 0 })
                              .map(function(item) { return { id: String(item.id), url: item.url, name: typeof item.name === "string" ? item.name : "Emoji do Discord", animated: !!item.animated } }) : []
        // Profile notifications also carry loading and selection changes. Keep the model
        // stable when its actual images have not changed, so animated images keep their cache.
        let changed = rows.length !== _customEmojiRows.length
        for (let i = 0; !changed && i < rows.length; ++i) {
            const old = _customEmojiRows[i], row = rows[i]
            changed = old.id !== row.id || old.url !== row.url || old.name !== row.name || !!old.animated !== !!row.animated
        }
        if (changed) _customEmojiRows = rows
        if (_wasEmojiLoading && !backend.emojiLoading) _completedEmojiRequest = true
        _wasEmojiLoading = backend.emojiLoading
    }
    function requestDiscordEmojisOnce() {
        if (!_discordEmojisExpanded || _requestedThisExpansion || !backend.tokenConfigured || !backend.emojiEnabled || customEmojis.length) return
        // An in-flight fetch counts for this opening, even if the user folds and opens it.
        _requestedThisExpansion = true
        if (!backend.emojiLoading) backend.refreshEmojis()
    }
    function toggleDiscordEmojis() {
        _discordEmojisExpanded = !_discordEmojisExpanded
        _requestedThisExpansion = false
        if (_discordEmojisExpanded) requestDiscordEmojisOnce()
    }
    Component.onCompleted: syncDiscordEmojis()
    Connections {
        target: backend
        ignoreUnknownSignals: true
        function onProfileChanged() { panel.syncDiscordEmojis() }
        function onSettingsChanged() { panel.requestDiscordEmojisOnce() }
    }
    Connections {
        target: AppTheme
        function onMotionEnabledChanged() {
            if (!AppTheme.motionEnabled) {
                accordionHeightAnimation.complete()
                accordionOpacityAnimation.complete()
                arrowRotationAnimation.complete()
            }
        }
    }
    width: 540; height: 566
    MouseArea { anchors.fill: parent; onPressed: mouse => mouse.accepted = true }
    LabelText { x: 28; y: 27; text: "Letras e status"; font.pixelSize: 19; font.weight: Font.DemiBold }
    IconButton { x: parent.width - 62; y: 18; width: 38; height: 38; iconSize: 17; iconName: "x"; backdrop: panel.backdrop; hint: "Fechar"; onClicked: panel.closeRequested() }
    ScrollView {
        ScrollBar.vertical: ScrollBar { property bool preserveNativeDrag: true }
        id: scroll
        objectName: "lyricsSettingsScroll"
        x: 28; y: 82; width: parent.width - 56; height: parent.height - 106
        contentWidth: availableWidth; clip: true
        Column {
            width: scroll.availableWidth; spacing: 22
            RowLayout {
                width: parent.width
                Column {
                    Layout.fillWidth: true; spacing: 5
                    LabelText { text: "Delay da letra"; font.pixelSize: 13; font.weight: Font.DemiBold }
                    LabelText { text: "+ atrasa · − adianta"; color: AppTheme.muted; font.pixelSize: 11 }
                }
                GlassNumber {
                    id: delay; objectName: "lyricsDelayControl"
                    backdrop: panel.backdrop
                    from: -5000; to: 5000; stepSize: 50; value: backend.lyricsDelayMs
                    editable: true; implicitWidth: 155
                    onValueModified: backend.saveLyricsDelay(value)
                    textFromValue: function(value) { return value + " ms" }
                    valueFromText: function(text) { return parseInt(text) || 0 }
                    palette.text: AppTheme.text; palette.base: AppTheme.input; palette.button: AppTheme.surface; palette.buttonText: AppTheme.text; palette.mid: AppTheme.stroke
                    Accessible.name: "Delay da letra em milissegundos"
                }
            }
            RowLayout {
                width: parent.width
                Column {
                    Layout.fillWidth: true; spacing: 5
                    LabelText { text: "Atualização do Discord"; font.pixelSize: 13; font.weight: Font.Medium }
                    LabelText { text: "Intervalo entre mudanças no status"; color: AppTheme.muted; font.pixelSize: 11 }
                }
                GlassNumber {
                    backdrop: panel.backdrop
                    from: 1; to: 3600; value: backend.interval; editable: true; implicitWidth: 120
                    textFromValue: function(value) { return value + " s" }
                    valueFromText: function(text) { return parseInt(text) || 1 }
                    onValueModified: backend.saveInterval(value)
                    palette.text: AppTheme.text; palette.base: AppTheme.input; palette.button: AppTheme.surface; palette.buttonText: AppTheme.text
                    Accessible.name: "Intervalo de atualização do Discord"
                }
            }
            Rectangle { width: parent.width; height: 1; color: AppTheme.stroke }
            Column {
                width: parent.width; spacing: 12
                RowLayout {
                    width: parent.width
                    Column { Layout.fillWidth: true; spacing: 5; LabelText { text: "Emoji no status"; font.pixelSize: 13; font.weight: Font.Medium } LabelText { text: "Selecionado"; font.pixelSize: 11; color: AppTheme.muted } }
                    EmojiView { emoji: backend.selectedEmoji; Layout.preferredWidth: 38; Layout.preferredHeight: 38; opacity: backend.emojiEnabled ? 1 : 0.45 }
                    SettingsSwitch { checked: backend.emojiEnabled; onToggled: backend.setEmojiEnabled(checked); Accessible.name: "Emoji no status" }
                }
                Flow {
                    width: parent.width; spacing: 9; enabled: backend.emojiEnabled; opacity: enabled ? 1 : 0.4
                    Repeater {
                        model: ["🎵", "🎧", "🖤", "✨", "💜", "🎸"]
                        delegate: AbstractButton {
                            required property string modelData
                            width: 42; height: 40
                            background: Rectangle { radius: 12; color: backend.selectedEmoji.name === modelData && !backend.selectedEmoji.id ? "#38a0c5f5" : AppTheme.input; border.color: AppTheme.stroke }
                            contentItem: Text { text: modelData; font.pixelSize: 22; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                            onClicked: backend.selectEmoji("", modelData, false)
                        }
                    }
                }
                Column {
                    id: discordEmojiSection
                    objectName: "discordEmojiSection"
                    width: parent.width; spacing: 4
                    AbstractButton {
                        id: expandButton
                        objectName: "expandButton"
                        width: parent.width; height: 42
                        hoverEnabled: true; focusPolicy: Qt.StrongFocus
                        Accessible.name: panel.discordEmojisExpanded ? "Recolher emojis do Discord" : "Expandir emojis do Discord"
                        onClicked: panel.toggleDiscordEmojis()
                        background: Rectangle {
                            radius: 11
                            color: expandButton.down ? "#14ffffff" : expandButton.hovered ? "#09ffffff" : "transparent"
                            border.color: expandButton.activeFocus ? AppTheme.accent : "transparent"
                        }
                        contentItem: Item {
                            LabelText {
                                anchors.left: parent.left; anchors.leftMargin: 2; anchors.verticalCenter: parent.verticalCenter
                                text: "Emojis do Discord"; font.pixelSize: 12; font.weight: Font.Medium
                            }
                            LabelText {
                                anchors.right: expandArrow.left; anchors.rightMargin: 12; anchors.verticalCenter: parent.verticalCenter
                                text: backend.emojiLoading ? "Buscando emojis…" : panel.customEmojis.length ? panel.customEmojis.length + " disponíveis" : ""
                                color: AppTheme.muted; font.pixelSize: 10
                            }
                            Image {
                                id: expandArrow
                                anchors.right: parent.right; anchors.rightMargin: 9; anchors.verticalCenter: parent.verticalCenter
                                width: 17; height: 17; sourceSize: Qt.size(17, 17)
                                source: "../../assets/icons/" + AppTheme.iconDirectory + "chevron-down.svg"
                                opacity: 0.84; rotation: panel.discordEmojisExpanded ? 180 : 0
                                Behavior on rotation {
                                    enabled: AppTheme.motionEnabled && panel.visible
                                    NumberAnimation { id: arrowRotationAnimation; duration: 230; easing.type: Easing.OutCubic }
                                }
                            }
                        }
                        HoverHandler { cursorShape: Qt.PointingHandCursor }
                    }
                    Item {
                        id: emojiReveal
                        objectName: "discordEmojiReveal"
                        width: parent.width
                        height: panel.discordEmojisExpanded ? emojiContents.implicitHeight : 0
                        opacity: panel.discordEmojisExpanded ? 1 : 0
                        visible: height > 0; clip: true
                        Behavior on height {
                            enabled: AppTheme.motionEnabled && panel.visible
                            NumberAnimation { id: accordionHeightAnimation; duration: 280; easing.type: Easing.OutCubic }
                        }
                        Behavior on opacity {
                            enabled: AppTheme.motionEnabled && panel.visible
                            NumberAnimation { id: accordionOpacityAnimation; duration: 160; easing.type: Easing.OutCubic }
                        }
                        Column {
                            id: emojiContents
                            width: parent.width; spacing: 6
                            GridView {
                                id: emojiGrid
                                objectName: "discordEmojiGrid"
                                property bool preserveNativeDrag: true
                                width: parent.width
                                height: count ? Math.min(3, Math.ceil(count / Math.max(1, Math.floor(width / cellWidth)))) * cellHeight : 0
                                visible: count > 0; clip: true; cellWidth: 46; cellHeight: 46
                                model: panel.customEmojis
                                enabled: panel.discordEmojisExpanded && backend.emojiEnabled
                                interactive: enabled && contentHeight > height
                                opacity: backend.emojiEnabled ? 1 : 0.4
                                ScrollBar.vertical: ScrollBar { property bool preserveNativeDrag: true }
                                delegate: AbstractButton {
                                    id: emojiTile
                                    required property var modelData
                                    readonly property url imageSource: modelData.url
                                    objectName: "discordEmoji_" + modelData.id
                                    width: 41; height: 41; hoverEnabled: true
                                    background: Rectangle { radius: 11; color: backend.selectedEmoji.id === emojiTile.modelData.id ? "#38a0c5f5" : "transparent"; border.color: emojiTile.hovered ? AppTheme.stroke : "transparent" }
                                    contentItem: AnimatedImage {
                                        objectName: "discordEmojiImage_" + emojiTile.modelData.id
                                        source: emojiTile.imageSource; sourceSize: Qt.size(64,64); fillMode: Image.PreserveAspectFit
                                        playing: panel.visible && panel.discordEmojisExpanded && AppTheme.renderActive && emojiTile.visible && emojiTile.y + emojiTile.height > emojiGrid.contentY && emojiTile.y < emojiGrid.contentY + emojiGrid.height && status === Image.Ready
                                        cache: true
                                    }
                                    onClicked: backend.selectEmoji(modelData.id, modelData.name, !!modelData.animated)
                                    ToolTip.visible: hovered && panel.discordEmojisExpanded; ToolTip.text: modelData.name || "Emoji do Discord"
                                    Accessible.name: modelData.name || "Emoji do Discord"
                                }
                            }
                            LabelText {
                                objectName: "discordEmojiEmptyState"
                                width: parent.width; topPadding: 5; bottomPadding: 10
                                visible: !panel.customEmojis.length && backend.tokenConfigured && !backend.emojiLoading
                                text: backend.emojiLoading ? "Buscando emojis…" : panel._completedEmojiRequest ? "Discord não retornou emojis." : "Nenhum emoji disponível"
                                color: AppTheme.muted; font.pixelSize: 11; wrapMode: Text.WordWrap
                            }
                        }
                    }
                }
                LabelText { visible: !backend.tokenConfigured; text: "Conecte uma conta para carregar os emojis do Discord."; color: AppTheme.muted; font.pixelSize: 11 }
            }
            Rectangle { width: parent.width; height: 1; color: AppTheme.stroke }
            Column {
                width: parent.width; spacing: 11
                RowLayout {
                    width: parent.width
                    Column { Layout.fillWidth: true; spacing: 5; LabelText { text: "Sem música / pausado"; font.pixelSize: 13; font.weight: Font.Medium } LabelText { text: "Mostrar um texto quando não houver reprodução"; font.pixelSize: 11; color: AppTheme.muted } }
                    SettingsSwitch { checked: backend.idleEnabled; onToggled: backend.setIdleEnabled(checked); Accessible.name: "Status sem música ou pausado" }
                }
                InputField { width: parent.width; text: backend.idleText; enabled: backend.idleEnabled; opacity: enabled ? 1 : 0.4; maximumLength: 128; placeholderText: "Pausado."; onEditingFinished: backend.saveIdleText(text) }
            }
            Column {
                width: parent.width; spacing: 11
                RowLayout {
                    width: parent.width
                    Column { Layout.fillWidth: true; spacing: 5; LabelText { text: "Música sem letra"; font.pixelSize: 13; font.weight: Font.Medium } LabelText { text: "Texto para trechos instrumentais ou sem letra"; font.pixelSize: 11; color: AppTheme.muted } }
                    SettingsSwitch { checked: backend.instrumentalEnabled; onToggled: backend.setInstrumentalEnabled(checked); Accessible.name: "Status de música sem letra" }
                }
                InputField { width: parent.width; text: backend.instrumentalText; enabled: backend.instrumentalEnabled; opacity: enabled ? 1 : 0.4; maximumLength: 128; placeholderText: "{title} — {artist}"; onEditingFinished: backend.saveInstrumentalText(text) }
                LabelText { text: "{title} = música  ·  {artist} = artista"; color: AppTheme.muted; font.pixelSize: 10 }
            }
            Item { width: 1; height: 5 }
        }
    }
}
