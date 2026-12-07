import QtQuick

Item {
    id: frame
    property Item backdrop
    property real radius: 32
    property bool glassEnabled: true
    property real reflectionIntensity: AppTheme.reflectionGain
    ShaderEffectSource {
        id: wallpaperTexture
        sourceItem: frame.glassEnabled && frame.visible ? frame.backdrop : null
        live: AppTheme.renderActive && frame.visible
        hideSource: false
        visible: false
        smooth: true
        textureSize: Qt.size(Math.max(1, Math.ceil(frame.width * Screen.devicePixelRatio * AppTheme.samplingScale)), Math.max(1, Math.ceil(frame.height * Screen.devicePixelRatio * AppTheme.samplingScale)))
    }
    ShaderEffect {
        anchors.fill: parent
        visible: frame.glassEnabled
        fragmentShader: "../shaders/window-frame.frag.qsb"
        property var source: wallpaperTexture
        property point uSize: Qt.point(frame.width, frame.height)
        property real uRadius: frame.radius
        property real uReflectionIntensity: frame.reflectionIntensity
    }
    Rectangle {
        anchors.fill: parent
        anchors.margins: 0.5
        radius: frame.radius
        color: "transparent"
        border.color: "#60cad8e9"
        border.width: 1
        visible: !frame.glassEnabled
    }
}
