pragma Singleton
import QtQuick

QtObject {
    property bool renderActive: true
    readonly property bool lightweight: backend.lightweightMode
    readonly property bool motionEnabled: renderActive && !lightweight
    readonly property real waveGain: backend.liquidGlassEnabled && motionEnabled ? backend.waveIntensity / 100 : 0
    readonly property real stretchGain: backend.liquidGlassEnabled && motionEnabled ? backend.stretchIntensity / 100 : 0
    readonly property real reflectionGain: backend.reflectionIntensity / 100
    // The normal material keeps native density. The light preset captures fewer backdrop pixels.
    readonly property real samplingScale: lightweight ? 0.65 : 1
    readonly property bool darkText: backend.effectiveTheme === "dark"
    readonly property color text: darkText ? "#182334" : "#f1f5fc"
    readonly property color muted: darkText ? "#394b61" : "#c1d0e2"
    readonly property color surface: "#152336"
    readonly property color input: "#5508101c"
    readonly property color stroke: "#38d8e8ff"
    readonly property color accent: "#a8d0ff"
    readonly property string iconDirectory: ""
    readonly property var glassTint: [0.015,0.025,0.04,0.06]
}
