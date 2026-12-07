import QtQuick
import QtQuick.Controls

AbstractButton {
    id: button
    property Item backdrop
    implicitWidth: label.implicitWidth + 32; implicitHeight: 42
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    readonly property bool jellyEnabled: AppTheme.motionEnabled && AppTheme.stretchGain > 0 && visible
    property point pressGrip: Qt.point(width * 0.5, height * 0.5)
    property real compression: down && jellyEnabled ? AppTheme.stretchGain : 0
    property real hoverLift: hovered && jellyEnabled ? AppTheme.stretchGain : 0
    Behavior on hoverLift { enabled: button.jellyEnabled; NumberAnimation { id: hoverMotion; duration: 230; easing.type: Easing.OutBack; easing.overshoot: 0.7 } }
    Behavior on compression { enabled: button.jellyEnabled; NumberAnimation { id: compressionMotion; duration: button.down ? 100 : 330; easing.type: Easing.OutBack; easing.overshoot: 1.0 } }
    transform: [
        Translate { x: Math.max(-1.2, Math.min(1.2, (button.pressGrip.x - button.width * 0.5) * 0.025)) * button.compression; y: button.compression * 0.7 },
        Scale {
            origin.x: button.pressGrip.x; origin.y: button.pressGrip.y
            xScale: 1 + button.compression * 0.017 + button.hoverLift * 0.009
            yScale: 1 - button.compression * 0.043 + button.hoverLift * 0.018
        }
    ]
    onPressed: {
        const point = hovered ? pointer.point.position : Qt.point(width / 2, height / 2)
        pressGrip = point
        if (!backend.liquidGlassEnabled) clickLight.trigger(point)
    }
    background: Item {
        GlassPane {
            id: material
            objectName: "actionLiquidMaterial"
            anchors.fill: parent; backdrop: button.backdrop; radius: 14; opacity: button.enabled ? 1 : 0.35
            pressure: button.down ? 1 : 0
            Behavior on pressure { enabled: AppTheme.motionEnabled && button.visible; NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
            followsMovement: hoverMotion.running || compressionMotion.running
        }
        Rectangle { anchors.fill: parent; radius: 14; color: button.hovered ? "#0cddedff" : "transparent"; border.color: button.activeFocus ? "#9ac8f2ff" : "transparent"; Behavior on color { enabled: AppTheme.motionEnabled && button.visible; ColorAnimation { duration: 130 } } }
        ClickRipple { id: clickLight; anchors.fill: parent; cornerRadius: 14; visible: running && !material.waterActive }
    }
    contentItem: LabelText { id: label; text: button.text; font.pixelSize: 12; font.weight: Font.Medium; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; opacity: button.enabled ? 1 : 0.4 }
    HoverHandler { id: pointer; cursorShape: Qt.PointingHandCursor }
    onJellyEnabledChanged: if (!jellyEnabled) { hoverMotion.complete(); compressionMotion.complete() }
}
