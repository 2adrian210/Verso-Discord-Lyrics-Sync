import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ElasticGlassPane {
    id: panel
    signal closeRequested()
    width: 490; height: 600
    MouseArea { anchors.fill: parent; onPressed: mouse => mouse.accepted = true }
    LabelText { x: 28; y: 27; text: "Ajustes"; font.pixelSize: 19; font.weight: Font.DemiBold }
    IconButton {
        objectName: "settingsGitHub"
        x: parent.width - 108; y: 18; width: 38; height: 38
        iconSize: 18; iconName: "github"; backdrop: panel.backdrop
        hint: "GitHub · 2adrian210"
        onClicked: Qt.openUrlExternally("https://github.com/2adrian210")
    }
    IconButton { x: parent.width - 62; y: 18; width: 38; height: 38; iconSize: 17; iconName: "x"; backdrop: panel.backdrop; hint: "Fechar"; onClicked: panel.closeRequested() }
    ScrollView {
        objectName: "preferencesScroll"
        ScrollBar.vertical: ScrollBar { property bool preserveNativeDrag: true }
        x: 28; y: 82; width: parent.width - 56; height: parent.height - 106; clip: true
        contentWidth: availableWidth
        Column {
            width: parent.width; spacing: 22
            Column {
                width: parent.width; spacing: 12
                LabelText { text: "Cor das letras"; font.pixelSize: 13; font.weight: Font.DemiBold }
                Row {
                    width: parent.width; spacing: 9
                    Repeater {
                        model: [{id:"auto",name:"Wallpaper"},{id:"light",name:"Claras"},{id:"dark",name:"Escuras"}]
                        delegate: TextAction {
                            required property var modelData
                            width: (parent.width - 18) / 3; text: modelData.name; backdrop: panel.backdrop
                            opacity: backend.themeMode === modelData.id ? 1 : 0.6
                            onClicked: backend.setThemeMode(modelData.id)
                            Rectangle { anchors.bottom: parent.bottom; anchors.bottomMargin: 5; anchors.horizontalCenter: parent.horizontalCenter; width: 18; height: 2; radius: 1; color: AppTheme.accent; visible: backend.themeMode === modelData.id }
                        }
                    }
                }
            }
            Rectangle { width: parent.width; height: 1; color: AppTheme.stroke }
            RowLayout {
                width: parent.width
                Column { Layout.fillWidth: true; spacing: 5; LabelText { text: "Liquid Glass"; font.pixelSize: 13; font.weight: Font.Medium } LabelText { text: "Vidro nos controles e janelas"; font.pixelSize: 11; color: AppTheme.muted } }
                SettingsSwitch { checked: backend.liquidGlassEnabled; onToggled: backend.setLiquidGlassEnabled(checked); Accessible.name: "Liquid Glass" }
            }
            RowLayout {
                width: parent.width
                Column { Layout.fillWidth: true; spacing: 5; LabelText { text: "Relógio em vidro"; font.pixelSize: 13; font.weight: Font.Medium } LabelText { text: "Efeito nos números"; font.pixelSize: 11; color: AppTheme.muted } }
                SettingsSwitch { checked: backend.clockGlassEnabled; enabled: backend.liquidGlassEnabled && !backend.lightweightMode; opacity: enabled ? 1 : 0.45; onToggled: backend.setClockGlassEnabled(checked); Accessible.name: "Relógio em vidro" }
            }
            RowLayout {
                width: parent.width
                Column { Layout.fillWidth: true; spacing: 5; LabelText { text: "Modo leve"; font.pixelSize: 13; font.weight: Font.Medium } LabelText { text: "Menos movimento e uso de energia"; font.pixelSize: 11; color: AppTheme.muted } }
                SettingsSwitch { checked: backend.lightweightMode; onToggled: backend.setLightweightMode(checked); Accessible.name: "Modo leve" }
            }
            Column {
                width: parent.width; spacing: 8
                EffectSlider { width: parent.width; label: "Ondas"; value: backend.waveIntensity; enabled: backend.liquidGlassEnabled && !backend.lightweightMode; onEdited: amount => backend.setWaveIntensity(amount) }
                EffectSlider { width: parent.width; label: "Esticamento"; value: backend.stretchIntensity; enabled: backend.liquidGlassEnabled && !backend.lightweightMode; onEdited: amount => backend.setStretchIntensity(amount) }
                EffectSlider { width: parent.width; label: "Reflexos"; value: backend.reflectionIntensity; enabled: backend.liquidGlassEnabled; onEdited: amount => backend.setReflectionIntensity(amount) }
                LabelText { text: "Ajuste o movimento e o brilho do vidro"; font.pixelSize: 10; color: AppTheme.muted }
            }
            Rectangle { width: parent.width; height: 1; color: AppTheme.stroke }
            RowLayout {
                width: parent.width
                Column { Layout.fillWidth: true; spacing: 5; LabelText { text: "Iniciar com o Windows"; font.pixelSize: 13; font.weight: Font.Medium } LabelText { text: "Rodar em segundo plano"; font.pixelSize: 11; color: AppTheme.muted } }
                SettingsSwitch { checked: backend.autostart; onToggled: backend.setAutostart(checked); Accessible.name: "Iniciar com Windows" }
            }
        }
    }
}
