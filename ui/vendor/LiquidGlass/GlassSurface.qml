// Apache-2.0. Modified by Verso: clear optical material, interaction and expanded refraction capture.
// A rounded piece of Liquid Glass with children on top. It refracts `backdrop` live, every
// frame: a ShaderEffectSource renders the part of the backdrop under the glass, and GlassEffect runs the
// production material over it. Put it over the backdrop (siblings in the same parent, say), never inside it.
import QtQuick
import "material.js" as Material

Item {
    id: root

    /** The item the glass refracts: the page, a ListView, an Image. Keep the glass outside it. */
    property Item backdrop
    /** What the glass sees where the backdrop is transparent (a ListView's empty margins, say): the
        window's colour, usually. The material needs an opaque backdrop. */
    property color backdropColor: "white"
    /** Corner radius, logical pixels. */
    property real radius: 20
    /** The dark material. */
    property bool dark: false
    property bool clear: false
    property bool opticalEnabled: true
    property bool renderActive: true
    property real sampleScale: 1
    property real reflectionIntensity: 1
    property real waveIntensity: 1
    property bool lowCost: false
    property real pressure: 0
    // Local DIPs. Drag flow tilts the water surface; impulses create travelling, damped waves.
    property point flow: Qt.point(0, 0)
    property point waterOrigin0: Qt.point(0, 0)
    property point waterOrigin1: Qt.point(0, 0)
    property real waterAge0: 3
    property real waterAge1: 3
    property real waterForce0: 0
    property real waterForce1: 0
    property double waterStarted0: 0
    property double waterStarted1: 0
    property int nextWaterSlot: 0
    readonly property bool wavesRunning: (waterForce0 > 0 && waterAge0 < 2.4) || (waterForce1 > 0 && waterAge1 < 2.4)
    readonly property bool waterActive: opticalEnabled && renderActive && visible && waveIntensity > 0 && (wavesRunning || Math.abs(flow.x) + Math.abs(flow.y) > 0.05)
    function disturb(point, strength) {
        if (!opticalEnabled || !renderActive || waveIntensity <= 0 || !visible || width <= 0 || height <= 0) return
        const gain = Math.max(0.1, Math.min(1.8, strength === undefined ? 1 : strength))
        const origin = point || Qt.point(width / 2, height / 2)
        if (nextWaterSlot === 0) {
            waterOrigin0 = origin; waterForce0 = gain; waterStarted0 = Date.now(); waterAge0 = 0
        } else {
            waterOrigin1 = origin; waterForce1 = gain; waterStarted1 = Date.now(); waterAge1 = 0
        }
        nextWaterSlot = 1 - nextWaterSlot
    }
    function stopWater() {
        waterForce0 = 0; waterForce1 = 0
        waterAge0 = 3; waterAge1 = 3
    }
    FrameAnimation {
        running: root.opticalEnabled && root.renderActive && root.waveIntensity > 0 && root.visible && root.wavesRunning
        onTriggered: {
            const now = Date.now()
            if (root.waterAge0 < 2.4) root.waterAge0 = Math.min(2.4, (now - root.waterStarted0) / 1000)
            if (root.waterAge1 < 2.4) root.waterAge1 = Math.min(2.4, (now - root.waterStarted1) / 1000)
        }
    }
    /** 0 to 100. */
    property real tintAmount: 50
    /** Toward the light (y up is negative); Qt.point(0, -1) is iOS 27's measured overhead light. */
    property point light: Qt.point(-0.35, -0.94)
    /** [r, g, b, a] in sRGB 0..1 replacing the tint colour and opacity, or null. */
    property var tint: null
    /** 0 to 1: glass materializes in and out rather than fading. */
    property real materialize: 1
    /** 0 to 1, the accessibility settings. */
    property real reducedTransparency: 0
    property real increasedContrast: 0
    /** Re-map the glass onto the backdrop every frame, for glass or a backdrop that moves without
        changing its geometry properties (inside an animated parent, say). A backdrop that scrolls its
        own content, like a ListView, needs none of this: the glass stays where it is over it. */
    property bool followsMovement: false
    // Child glass (buttons inside a panel) must follow its parent's spring and page transition too.
    readonly property bool ancestorMoving: {
        let item = parent
        while (item) {
            if (item.moving === true) return true
            item = item.parent
        }
        return false
    }
    /** Children are drawn on top of the glass. */
    default property alias content: contentItem.data
    /** The shader's status (ShaderEffect.Compiled 0, Uncompiled 1, Error 2) and its log, for diagnostics.
        An int, so hosts that cannot convert the enum (PySide) can read it. */
    readonly property int shaderStatus: effect.status
    readonly property string shaderLog: effect.log

    // Clear refraction samples outside the silhouette; keep sufficient captured backdrop there.
    readonly property real dpr: Screen.devicePixelRatio > 0 ? Screen.devicePixelRatio : 1
    readonly property real padUnits: clear ? 48 : 2 / dpr

    function updateSourceRect() {
        if (!backdrop) return
        const r = backdrop.mapFromItem(root, -padUnits, -padUnits, width + 2 * padUnits, height + 2 * padUnits)
        if (r.x !== backdropTexture.sourceRect.x || r.y !== backdropTexture.sourceRect.y ||
                r.width !== backdropTexture.sourceRect.width || r.height !== backdropTexture.sourceRect.height)
            backdropTexture.sourceRect = r
    }

    function updateUniforms() {
        if (!effect || width <= 0 || height <= 0) return
        const values = Material.uniforms({
            radius: radius, dark: dark, clear: clear, pressure: pressure, tintAmount: tintAmount, light: [light.x, light.y], tint: tint,
            materialize: materialize, reducedTransparency: reducedTransparency, increasedContrast: increasedContrast,
            reflectionIntensity: reflectionIntensity, lowCost: lowCost,
        }, width * dpr, height * dpr, dpr)
        values.uBase = [backdropColor.r, backdropColor.g, backdropColor.b]
        values.uPad = [padUnits * dpr]
        effect.setUniforms(values)
    }

    ShaderEffectSource {
        id: backdropTexture
        sourceItem: root.opticalEnabled && root.visible ? root.backdrop : null
        live: root.renderActive && root.visible
        hideSource: false
        visible: false
        smooth: true
        textureSize: Qt.size(Math.max(1, Math.ceil(effect.width * root.dpr * root.sampleScale)), Math.max(1, Math.ceil(effect.height * root.dpr * root.sampleScale)))
    }

    GlassEffect {
        id: effect
        visible: root.opticalEnabled
        x: -root.padUnits
        y: -root.padUnits
        width: root.width + 2 * root.padUnits
        height: root.height + 2 * root.padUnits
        source: backdropTexture
        field: backdropTexture   // the shape is analytic; the field is bound but unread
        uLayerSize: Qt.point(width * root.dpr, height * root.dpr)
        uWater0: Qt.vector4d(root.waterOrigin0.x * root.dpr, root.waterOrigin0.y * root.dpr, root.waterAge0, root.waterForce0 * root.dpr * root.waveIntensity)
        uWater1: Qt.vector4d(root.waterOrigin1.x * root.dpr, root.waterOrigin1.y * root.dpr, root.waterAge1, root.waterForce1 * root.dpr * root.waveIntensity)
        uWaterFlow: Qt.point(root.flow.x * root.dpr * root.waveIntensity, root.flow.y * root.dpr * root.waveIntensity)
        uWaterDpr: root.dpr
    }

    Item {
        id: contentItem
        anchors.fill: parent
    }

    FrameAnimation {
        running: root.opticalEnabled && root.renderActive && (root.followsMovement || root.ancestorMoving) && root.visible && root.backdrop !== null
        onTriggered: root.updateSourceRect()
    }
    onXChanged: updateSourceRect()
    onYChanged: updateSourceRect()
    Connections {
        target: root.backdrop
        ignoreUnknownSignals: true
        function onXChanged() { root.updateSourceRect() }
        function onYChanged() { root.updateSourceRect() }
        function onWidthChanged() { root.updateSourceRect() }
        function onHeightChanged() { root.updateSourceRect() }
    }

    // Keep the optical silhouette in the same resize frame as its content.
    onWidthChanged: { updateUniforms(); updateSourceRect() }
    onHeightChanged: { updateUniforms(); updateSourceRect() }
    onRadiusChanged: Qt.callLater(updateUniforms)
    onDarkChanged: Qt.callLater(updateUniforms)
    onClearChanged: { Qt.callLater(updateUniforms); updateSourceRect() }
    onPressureChanged: Qt.callLater(updateUniforms)
    onTintAmountChanged: Qt.callLater(updateUniforms)
    onReflectionIntensityChanged: Qt.callLater(updateUniforms)
    onLowCostChanged: Qt.callLater(updateUniforms)
    onWaveIntensityChanged: if (waveIntensity <= 0) stopWater()
    onLightChanged: Qt.callLater(updateUniforms)
    onTintChanged: Qt.callLater(updateUniforms)
    onMaterializeChanged: Qt.callLater(updateUniforms)
    onReducedTransparencyChanged: Qt.callLater(updateUniforms)
    onIncreasedContrastChanged: Qt.callLater(updateUniforms)
    onBackdropColorChanged: Qt.callLater(updateUniforms)
    onDprChanged: Qt.callLater(updateUniforms)
    onPadUnitsChanged: { Qt.callLater(updateUniforms); updateSourceRect() }
    onBackdropChanged: updateSourceRect()
    onVisibleChanged: if (!visible) stopWater()
    onOpticalEnabledChanged: if (!opticalEnabled) stopWater()
    onRenderActiveChanged: {
        if (!renderActive) stopWater()
        else Qt.callLater(updateSourceRect)
    }
    Component.onCompleted: { updateUniforms(); updateSourceRect() }
}
