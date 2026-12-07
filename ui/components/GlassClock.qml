import QtQuick

Item {
    id: root
    objectName: "glassClock"
    property Item backdrop
    property string text: "00:00"
    property real pixelSize: 94
    property bool glassEnabled: true
    property bool lightTheme: false
    property real reflectionIntensity: AppTheme.reflectionGain
    readonly property real pad: 24
    implicitWidth: glyph.implicitWidth
    implicitHeight: glyph.implicitHeight
    Accessible.role: Accessible.StaticText
    Accessible.name: text

    function updateBackdrop() {
        if (!backdrop || width <= 0 || height <= 0) return
        backgroundTexture.sourceRect = backdrop.mapFromItem(root, -pad, -pad, width + 2 * pad, height + 2 * pad)
    }

    Text {
        id: glyph
        text: root.text
        font.family: "DM Sans"
        font.pixelSize: root.pixelSize
        font.weight: Font.DemiBold
        font.letterSpacing: -3
        color: root.lightTheme ? "#172333" : "#f1f6ff"
        visible: !root.glassEnabled
        renderType: Text.QtRendering
    }
    ShaderEffectSource {
        id: glyphTexture
        sourceItem: root.glassEnabled && root.visible ? glyph : null
        sourceRect: Qt.rect(0, 0, root.width, root.height)
        textureSize: Qt.size(Math.ceil(root.width * Screen.devicePixelRatio), Math.ceil(root.height * Screen.devicePixelRatio))
        hideSource: root.glassEnabled
        live: AppTheme.renderActive && root.visible
        visible: false
        smooth: true
    }
    ShaderEffectSource {
        id: backgroundTexture
        sourceItem: root.glassEnabled && root.visible ? root.backdrop : null
        textureSize: Qt.size(Math.ceil(effect.width * Screen.devicePixelRatio), Math.ceil(effect.height * Screen.devicePixelRatio))
        hideSource: false
        live: AppTheme.renderActive && root.visible
        visible: false
        smooth: true
    }
    ShaderEffectSource {
        id: environmentTexture
        sourceItem: root.glassEnabled && root.visible ? root.backdrop : null
        textureSize: Qt.size(1024, Math.max(1, Math.round(1024 * (root.backdrop ? root.backdrop.height / Math.max(root.backdrop.width, 1) : 1))))
        hideSource: false
        live: AppTheme.renderActive && root.visible
        visible: false
        smooth: true
    }
    ShaderEffect {
        id: effect
        x: -root.pad; y: -root.pad
        width: root.width + 2 * root.pad
        height: root.height + 2 * root.pad
        visible: root.glassEnabled
        fragmentShader: "../shaders/glass-clock.frag.qsb"
        property var source: backgroundTexture
        property var glyphMask: glyphTexture
        property var environmentMap: environmentTexture
        property point uSize: Qt.point(root.width, root.height)
        property point uLayerSize: Qt.point(width, height)
        property real uPad: root.pad
        property real uLightTheme: 0
        property real uReflectionIntensity: root.reflectionIntensity
        property point uLight: pointer.hovered ? Qt.point((pointer.point.position.x / root.width - 0.5) * 0.9, -0.9) : Qt.point(-0.4, -0.9)
    }
    HoverHandler { id: pointer }
    Connections {
        target: root.backdrop
        ignoreUnknownSignals: true
        function onWidthChanged() { Qt.callLater(root.updateBackdrop) }
        function onHeightChanged() { Qt.callLater(root.updateBackdrop) }
    }
    // The clock sits inside a Column; layout of that parent can move it without changing local x/y.
    Connections {
        target: root.parent
        ignoreUnknownSignals: true
        function onXChanged() { Qt.callLater(root.updateBackdrop) }
        function onYChanged() { Qt.callLater(root.updateBackdrop) }
    }
    onWidthChanged: Qt.callLater(updateBackdrop)
    onHeightChanged: Qt.callLater(updateBackdrop)
    onXChanged: Qt.callLater(updateBackdrop)
    onYChanged: Qt.callLater(updateBackdrop)
    onVisibleChanged: if (visible) Qt.callLater(updateBackdrop)
    onGlassEnabledChanged: if (glassEnabled) Qt.callLater(updateBackdrop)
    Component.onCompleted: Qt.callLater(updateBackdrop)
}
