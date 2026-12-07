import QtQuick
import QtQuick.Controls
import LiquidGlass

AbstractButton {
    id: control
    property string iconName: "music-2"
    property Item backdrop
    property bool selected: false
    property bool glass: true
    property int iconSize: 21
    property string hint: ""
    implicitWidth: 48
    implicitHeight: 48
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    Accessible.name: hint
    readonly property bool jellyEnabled: AppTheme.motionEnabled && AppTheme.stretchGain > 0 && visible
    property point pressGrip: Qt.point(width * 0.5, height * 0.5)
    property real compression: down && jellyEnabled ? AppTheme.stretchGain : 0
    property real hoverLift: hovered && jellyEnabled ? AppTheme.stretchGain : 0
    readonly property bool motionRunning: hoverMotion.running || compressionMotion.running || clickLight.running || material.waterActive
    Behavior on hoverLift { enabled: control.jellyEnabled; NumberAnimation { id: hoverMotion; duration: 250; easing.type: Easing.OutBack; easing.overshoot: 0.7 } }
    Behavior on compression { enabled: control.jellyEnabled; NumberAnimation { id: compressionMotion; duration: control.down ? 105 : 340; easing.type: Easing.OutBack; easing.overshoot: 1.15 } }
    transform: [
        Translate { x: (control.pressGrip.x - control.width * 0.5) * control.compression * 0.045; y: control.compression * 0.8 },
        Scale {
            origin.x: control.pressGrip.x; origin.y: control.pressGrip.y
            xScale: 1 + control.compression * 0.046 + control.hoverLift * 0.018
            yScale: 1 - control.compression * 0.060 + control.hoverLift * 0.026
        }
    ]
    onPressed: {
        const point = hovered ? pointer.point.position : Qt.point(width / 2, height / 2)
        pressGrip = point
        if (!backend.liquidGlassEnabled) clickLight.trigger(point)
    }
    background: Item {
        GlassSurface {
            id: material
            objectName: "buttonLiquidMaterial"
            anchors.fill: parent
            visible: control.glass
            backdrop: control.backdrop
            backdropColor: "#142334"
            radius: width / 2
            dark: true
            clear: true
            opticalEnabled: control.glass && backend.liquidGlassEnabled
            renderActive: AppTheme.renderActive
            sampleScale: AppTheme.samplingScale
            reflectionIntensity: AppTheme.reflectionGain
            waveIntensity: AppTheme.waveGain
            lowCost: AppTheme.lightweight
            tintAmount: 0
            tint: AppTheme.glassTint
            pressure: control.down ? 1 : 0
            Behavior on pressure { enabled: AppTheme.motionEnabled && control.visible; NumberAnimation { duration: 190; easing.type: Easing.OutCubic } }
            light: control.hovered ? Qt.point((pointer.point.position.x / control.width - 0.5) * 0.9, -0.8 + (pointer.point.position.y / control.height - 0.5) * 0.4) : Qt.point(-0.35, -0.94)
            followsMovement: control.motionRunning
            Component.onCompleted: Qt.callLater(updateSourceRect)
        }
        Rectangle {
            anchors.fill: parent
            radius: width / 2
            color: AppTheme.surface; border.color: AppTheme.stroke
            visible: control.glass && !backend.liquidGlassEnabled
        }
        Rectangle {
            anchors.fill: parent
            radius: width / 2
            color: control.selected ? "#17dcecff" : control.hovered ? "#09ffffff" : "transparent"
            border.color: control.activeFocus ? "#d9edff" : control.selected ? "#68c3daff" : "transparent"
            border.width: 1
            Behavior on color { enabled: AppTheme.motionEnabled && control.visible; ColorAnimation { duration: 160 } }
        }
        ClickRipple { id: clickLight; anchors.fill: parent; cornerRadius: width / 2; visible: running && !material.waterActive }
    }
    contentItem: Image {
        source: "../../assets/icons/" + AppTheme.iconDirectory + control.iconName + ".svg"
        sourceSize: Qt.size(control.iconSize, control.iconSize)
        fillMode: Image.Pad
        opacity: control.enabled ? 0.94 : 0.35
    }
    ToolTip {
        visible: control.hovered && control.hint.length > 0
        delay: 450
        text: control.hint
        background: Rectangle { color: "#ed152131"; radius: 9; border.color: "#32ffffff" }
        contentItem: Text { text: control.hint; color: "#f3f6fa"; font.family: "DM Sans"; font.pixelSize: 12 }
    }
    onXChanged: Qt.callLater(material.updateSourceRect)
    onYChanged: Qt.callLater(material.updateSourceRect)
    onJellyEnabledChanged: if (!jellyEnabled) { hoverMotion.complete(); compressionMotion.complete() }
    onVisibleChanged: if (visible) Qt.callLater(material.updateSourceRect)
    HoverHandler { id: pointer; cursorShape: Qt.PointingHandCursor }
}
