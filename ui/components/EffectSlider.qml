import QtQuick
import QtQuick.Controls

Item {
    id: row
    property bool preserveNativeDrag: true
    property string label: ""
    property alias value: slider.value
    signal edited(int amount)
    implicitHeight: 55
    opacity: enabled ? 1 : 0.45
    LabelText { text: row.label; font.pixelSize: 12; font.weight: Font.Medium }
    LabelText { anchors.right: parent.right; text: Math.round(slider.value) + "%"; font.pixelSize: 11; color: AppTheme.muted }
    Slider {
        id: slider
        objectName: row.label + "IntensitySlider"
        x: 0; y: 22; width: parent.width; height: 28
        from: 0; to: 150; stepSize: 5
        Accessible.name: row.label
        Accessible.description: "Intensidade em porcentagem. Padrão: 100%."
        onPressedChanged: if (!pressed) row.edited(Math.round(value))
        onMoved: if (!pressed) row.edited(Math.round(value))
        background: Rectangle {
            x: slider.leftPadding; y: slider.topPadding + slider.availableHeight / 2 - height / 2
            width: slider.availableWidth; height: 3; radius: 1.5; color: "#32d8e8ff"
            Rectangle { width: slider.visualPosition * parent.width; height: parent.height; radius: parent.radius; color: AppTheme.accent }
            Rectangle { x: parent.width * 2 / 3 - 1; y: -2; width: 2; height: 7; radius: 1; color: "#7ed8e8ff" }
        }
        handle: Rectangle {
            x: slider.leftPadding + slider.visualPosition * (slider.availableWidth - width)
            y: slider.topPadding + slider.availableHeight / 2 - height / 2
            implicitWidth: 16; implicitHeight: 16; radius: 8
            color: slider.pressed ? "#ffffff" : "#edf6ff"
            border.color: slider.activeFocus ? AppTheme.accent : "#88c5def7"
            border.width: slider.activeFocus ? 2 : 1
        }
    }
}
