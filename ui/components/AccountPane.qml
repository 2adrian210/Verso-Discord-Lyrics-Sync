import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ElasticGlassPane {
    id: panel
    property bool adding: !backend.tokenConfigured && backend.accounts.length === 0
    signal closeRequested()
    width: 490; height: 540
    Connections { target: backend; function onProfileChanged() { if (backend.tokenConfigured) panel.adding = false } }
    MouseArea { anchors.fill: parent; onPressed: mouse => mouse.accepted = true }
    LabelText { x: 28; y: 27; text: "Contas"; font.pixelSize: 19; font.weight: Font.DemiBold }
    IconButton { x: parent.width - 62; y: 18; width: 38; height: 38; iconSize: 17; iconName: "x"; backdrop: panel.backdrop; hint: "Fechar"; onClicked: panel.closeRequested() }
    ScrollView {
        ScrollBar.vertical: ScrollBar { property bool preserveNativeDrag: true }
        x: 28; y: 78; width: parent.width - 56; height: parent.height - 102
        contentWidth: availableWidth
        clip: true
        Column {
            width: parent.width; spacing: 17
            Item {
                width: parent.width; height: 118
                Avatar { width: 98; height: 98; source: backend.avatarUrl; decorationSource: backend.avatarDecorationUrl; anchors.centerIn: parent }
            }
            Column {
                width: parent.width; spacing: 5
                LabelText { anchors.horizontalCenter: parent.horizontalCenter; text: backend.profileName; font.pixelSize: 22; font.weight: Font.DemiBold }
                LabelText { anchors.horizontalCenter: parent.horizontalCenter; text: backend.accountBusy ? "Conectando…" : backend.tokenConfigured ? "Discord conectado" : "Selecione ou vincule uma conta"; font.pixelSize: 11; color: AppTheme.muted }
            }
            Row {
                anchors.horizontalCenter: parent.horizontalCenter; spacing: 10
                TextAction { backdrop: panel.backdrop; text: "Trocar foto"; onClicked: backend.chooseAvatar() }
                TextAction { backdrop: panel.backdrop; text: "Deslogar"; visible: backend.tokenConfigured; onClicked: backend.logout() }
            }
            Rectangle { width: parent.width; height: 1; color: AppTheme.stroke }
            Column {
                width: parent.width; spacing: 6
                Repeater {
                    model: backend.accounts
                    delegate: Item {
                        required property var modelData
                        width: parent.width; height: 56
                        Rectangle { anchors.fill: parent; radius: 14; color: modelData.active ? "#24a0c5f5" : "transparent"; border.color: modelData.active ? AppTheme.stroke : "transparent" }
                        Avatar { x: 9; y: 8; width: 40; height: 40; source: modelData.avatar || ""; decorationSource: modelData.avatarDecoration || "" }
                        LabelText { x: 61; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 103; elide: Text.ElideRight; text: modelData.name; font.pixelSize: 13; font.weight: modelData.active ? Font.DemiBold : Font.Normal }
                        Image { x: parent.width - 29; anchors.verticalCenter: parent.verticalCenter; width: 16; height: 16; source: "../../assets/icons/" + AppTheme.iconDirectory + "check.svg"; visible: modelData.active }
                        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; enabled: !backend.accountBusy; onClicked: backend.switchAccount(modelData.id) }
                    }
                }
            }
            TextAction { backdrop: panel.backdrop; width: parent.width; text: "Vincular outra conta"; visible: !panel.adding; enabled: !backend.accountBusy; onClicked: { panel.adding = true; tokenField.forceActiveFocus() } }
            Column {
                width: parent.width; spacing: 10; visible: panel.adding
                LabelText { text: "Token do Discord"; font.pixelSize: 12; font.weight: Font.Medium }
                Row {
                    width: parent.width; spacing: 9
                    InputField {
                        id: tokenField; width: parent.width - 57; height: 46
                        echoMode: TextInput.Password; placeholderText: "Cole o token"; enabled: !backend.accountBusy
                        onAccepted: if (text.trim()) { backend.saveToken(text); text = "" }
                    }
                    IconButton { width: 46; height: 46; iconName: "arrow-right"; backdrop: panel.backdrop; hint: "Vincular conta"; enabled: !backend.accountBusy && tokenField.text.trim().length > 0; onClicked: { backend.saveToken(tokenField.text); tokenField.text = "" } }
                }
                TextAction { text: "Cancelar"; backdrop: panel.backdrop; visible: backend.tokenConfigured || backend.accounts.length > 0; onClicked: { tokenField.text = ""; panel.adding = false } }
            }
        }
    }
}
