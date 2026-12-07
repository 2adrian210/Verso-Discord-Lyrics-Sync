import QtQuick
import QtQuick.Window

// Keep this item beside the backdrop, never inside its captured subtree.
Item {
    id: lens
    required property Item backdrop
    required property var pointerState
    readonly property point sampleOrigin: backdrop ? parent.mapToItem(backdrop, x, y) : Qt.point(0, 0)
    readonly property real pixelRatio: Screen.devicePixelRatio || 1
    x: pointerState ? pointerState.x - 8 : 0
    y: pointerState ? pointerState.y - 6 : 0
    width: 42
    height: 42
    visible: pointerState ? pointerState.visible : false
    z: 100000
    enabled: false

    ShaderEffectSource {
        id: backdropSample
        sourceItem: lens.visible ? lens.backdrop : null
        sourceRect: Qt.rect(lens.sampleOrigin.x, lens.sampleOrigin.y, lens.width, lens.height)
        textureSize: Qt.size(Math.max(1, Math.ceil(lens.width * lens.pixelRatio * AppTheme.samplingScale)), Math.max(1, Math.ceil(lens.height * lens.pixelRatio * AppTheme.samplingScale)))
        live: lens.visible && AppTheme.renderActive
        hideSource: false
        recursive: false
        smooth: true
        visible: false
    }
    ShaderEffect {
        anchors.fill: parent
        property var source: backdropSample
        property point uSize: Qt.point(lens.width, lens.height)
        fragmentShader: "../shaders/cursor-glass.frag.qsb"
    }
}
