import QtQuick
import QtQuick.Controls

Item {
    id: intro
    property Item backdrop
    property string avatarSource: ""
    property real reveal: 0
    property bool revealed: false
    property bool skipNextTime: false
    readonly property bool moving: introReveal.running
    signal continueRequested()
    signal skipNextTimeToggled(bool checked)

    function phase(start, span) { return Math.max(0, Math.min(1, (reveal - start) / span)) }
    function revealContent() {
        if (!visible || revealed || !AppTheme.renderActive) return
        revealed = true
        if (AppTheme.motionEnabled) introReveal.start()
        else reveal = 1
    }
    NumberAnimation { id: introReveal; target: intro; property: "reveal"; from: 0; to: 1; duration: 720; easing.type: Easing.OutCubic }
    Connections {
        target: AppTheme
        function onRenderActiveChanged() {
            if (AppTheme.renderActive) intro.revealContent()
            else if (intro.revealed) introReveal.complete()
        }
        function onMotionEnabledChanged() { if (!AppTheme.motionEnabled && intro.revealed) introReveal.complete() }
    }
    onVisibleChanged: {
        if (visible) Qt.callLater(revealContent)
        else if (revealed) introReveal.complete()
    }

    component SocialButton: AbstractButton {
        id: social
        property Item backdrop
        property string iconSource
        implicitWidth: 154
        implicitHeight: 48
        hoverEnabled: true
        focusPolicy: Qt.StrongFocus
        Accessible.name: text
        Keys.onReturnPressed: clicked()
        Keys.onEnterPressed: clicked()
        scale: down ? 0.975 : hovered ? 1.025 : 1
        Behavior on scale { enabled: AppTheme.motionEnabled && social.visible; NumberAnimation { duration: 130; easing.type: Easing.OutCubic } }
        background: Item {
            GlassPane {
                anchors.fill: parent
                radius: 18
                backdrop: social.backdrop
                pressure: social.down ? 0.65 : 0
            }
            Rectangle {
                anchors.fill: parent
                radius: 18
                color: social.hovered ? "#10ffffff" : "transparent"
                border.color: social.activeFocus ? "#bfe1ff" : "#25e0edff"
                Behavior on color { enabled: AppTheme.motionEnabled && social.visible; ColorAnimation { duration: 120 } }
            }
        }
        contentItem: Item {
            Row {
                anchors.centerIn: parent
                spacing: 10
                Image {
                    width: 19; height: 19
                    anchors.verticalCenter: parent.verticalCenter
                    source: social.iconSource
                    sourceSize: Qt.size(38, 38)
                    fillMode: Image.PreserveAspectFit
                }
                Text {
                    text: social.text
                    anchors.verticalCenter: parent.verticalCenter
                    font.family: "DM Sans"
                    font.pixelSize: 13
                    font.weight: Font.Medium
                    color: "#f4f7fc"
                }
            }
        }
    }

    Column {
        width: Math.min(430, intro.width - 72)
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.verticalCenter: parent.verticalCenter
        anchors.verticalCenterOffset: -8
        spacing: 0

        Text {
            id: creditLabel
            opacity: intro.phase(0, 0.5)
            transform: Translate { y: (1 - creditLabel.opacity) * 8 }
            anchors.horizontalCenter: parent.horizontalCenter
            text: "Desenvolvido por"
            font.family: "DM Sans"
            font.pixelSize: 14
            font.weight: Font.Medium
            color: "#b8c7da"
        }
        Item { width: 1; height: 7 }
        Text {
            id: creatorName
            opacity: intro.phase(0.08, 0.55)
            transform: Translate { y: (1 - creatorName.opacity) * 10 }
            anchors.horizontalCenter: parent.horizontalCenter
            text: "2adrian210"
            font.family: "DM Sans"
            font.pixelSize: 34
            font.weight: Font.DemiBold
            font.letterSpacing: -1
            color: "#f5f8ff"
        }
        Item { width: 1; height: 29 }
        Item {
            id: portrait
            width: 160; height: 160
            opacity: intro.phase(0.18, 0.6)
            transform: [Translate { y: (1 - portrait.opacity) * 12 }, Scale { origin.x: 80; origin.y: 80; xScale: 0.97 + portrait.opacity * 0.03; yScale: xScale }]
            anchors.horizontalCenter: parent.horizontalCenter
            Avatar {
                anchors.centerIn: parent
                width: 160; height: 160
                source: intro.avatarSource
            }
        }
        Item { width: 1; height: 30 }
        Row {
            id: socials
            opacity: intro.phase(0.32, 0.6)
            transform: Translate { y: (1 - socials.opacity) * 10 }
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: 12
            SocialButton {
                objectName: "splashGitHub"
                text: "GitHub"
                backdrop: intro.backdrop
                iconSource: "../../assets/icons/github.svg"
                onClicked: Qt.openUrlExternally("https://github.com/2adrian210/Verso-Discord-Lyrics-Sync")
            }
            SocialButton {
                objectName: "splashDiscord"
                text: "Discord"
                backdrop: intro.backdrop
                iconSource: "../../assets/icons/discord.svg"
                onClicked: Qt.openUrlExternally("https://discord.gg/4X8MpAveNM")
            }
        }
        Item { width: 1; height: 18 }
        CheckBox {
            id: skipCredits
            objectName: "splashSkipCredits"
            anchors.horizontalCenter: parent.horizontalCenter
            opacity: intro.phase(0.4, 0.55)
            transform: Translate { y: (1 - skipCredits.opacity) * 8 }
            text: "Não mostrar novamente"
            checked: intro.skipNextTime
            implicitHeight: 36
            spacing: 10
            padding: 6
            hoverEnabled: true
            focusPolicy: Qt.StrongFocus
            Accessible.name: text
            onToggled: intro.skipNextTimeToggled(checked)
            indicator: Rectangle {
                x: skipCredits.leftPadding
                y: (skipCredits.height - height) / 2
                width: 20; height: 20; radius: 6
                color: skipCredits.checked ? "#7899b9" : skipCredits.hovered ? "#20ffffff" : "#10ffffff"
                border.color: skipCredits.activeFocus ? "#bfe1ff" : skipCredits.checked ? "#b3d1ed" : "#65b4c8de"
                Behavior on color { enabled: AppTheme.motionEnabled && skipCredits.visible; ColorAnimation { duration: 140 } }
                Image {
                    anchors.centerIn: parent
                    width: 14; height: 14
                    source: "../../assets/icons/check.svg"
                    sourceSize: Qt.size(28, 28)
                    opacity: skipCredits.checked ? 1 : 0
                    Behavior on opacity { enabled: AppTheme.motionEnabled && skipCredits.visible; NumberAnimation { duration: 120 } }
                }
            }
            contentItem: Text {
                text: skipCredits.text
                leftPadding: skipCredits.indicator.width + skipCredits.spacing
                color: skipCredits.hovered || skipCredits.activeFocus ? "#f4f8ff" : "#c3d0e1"
                font.family: "DM Sans"
                font.pixelSize: 12
                verticalAlignment: Text.AlignVCenter
            }
            background: Rectangle {
                radius: 10
                color: "transparent"
                border.color: skipCredits.activeFocus ? "#65bfe1ff" : "transparent"
            }
        }
        Item { width: 1; height: 8 }
        AbstractButton {
            id: enter
            opacity: intro.phase(0.46, 0.54)
            transform: Translate { y: (1 - enter.opacity) * 8 }
            objectName: "splashContinue"
            anchors.horizontalCenter: parent.horizontalCenter
            implicitWidth: 160
            implicitHeight: 38
            text: "Entrar no Verso"
            hoverEnabled: true
            focusPolicy: Qt.StrongFocus
            Accessible.name: text
            Keys.onReturnPressed: intro.continueRequested()
            Keys.onEnterPressed: intro.continueRequested()
            background: Rectangle {
                radius: 13
                color: enter.hovered || enter.down ? "#0dffffff" : "transparent"
                border.color: enter.activeFocus ? "#90c9e5ff" : "transparent"
            }
            contentItem: Text {
                text: enter.text + "  →"
                color: enter.hovered || enter.activeFocus ? "#f4f8ff" : "#c3d0e1"
                font.family: "DM Sans"
                font.pixelSize: 12
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
            }
            onClicked: intro.continueRequested()
        }
    }
    Component.onCompleted: Qt.callLater(function() { intro.revealContent(); if (intro.visible) enter.forceActiveFocus() })
}
