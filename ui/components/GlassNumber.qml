import QtQuick
import QtQuick.Controls

SpinBox {
    id: control
    property bool preserveNativeDrag: true
    property Item backdrop
    implicitWidth: 155; implicitHeight: 44
    leftPadding: 34; rightPadding: 34
    font.family: "DM Sans"; font.pixelSize: 12
    palette.text: AppTheme.text; palette.base: AppTheme.input; palette.buttonText: AppTheme.text
    background: GlassPane { anchors.fill: parent; radius: 14; backdrop: control.backdrop }
    up.indicator: Rectangle {
        x: control.width - width; width: 33; height: control.height; radius: 13
        color: control.up.pressed ? "#20b8d5fa" : "transparent"
        LabelText { anchors.centerIn: parent; text: "+"; font.pixelSize: 20; opacity: control.up.enabled ? 1 : 0.3 }
    }
    down.indicator: Rectangle {
        width: 33; height: control.height; radius: 13
        color: control.down.pressed ? "#20b8d5fa" : "transparent"
        LabelText { anchors.centerIn: parent; text: "−"; font.pixelSize: 20; opacity: control.down.enabled ? 1 : 0.3 }
    }
}
