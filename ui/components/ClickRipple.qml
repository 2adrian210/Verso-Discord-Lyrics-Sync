import QtQuick

Canvas {
    id: ripple
    property real cornerRadius: Math.min(width, height) / 2
    property real progress: 1
    property point origin: Qt.point(width / 2, height / 2)
    readonly property bool running: pulse.running
    visible: running
    antialiasing: true
    function trigger(point) {
        origin = point || Qt.point(width / 2, height / 2)
        pulse.restart()
    }
    onProgressChanged: requestPaint()
    onWidthChanged: if (running) requestPaint()
    onHeightChanged: if (running) requestPaint()
    NumberAnimation {
        id: pulse
        target: ripple; property: "progress"
        from: 0; to: 1; duration: 430
        easing.type: Easing.OutCubic
    }
    onPaint: {
        const c = getContext("2d")
        c.clearRect(0, 0, width, height)
        if (!running) return
        const r = Math.min(cornerRadius, width / 2, height / 2)
        c.save()
        c.beginPath()
        c.moveTo(r, 0); c.lineTo(width - r, 0)
        c.quadraticCurveTo(width, 0, width, r)
        c.lineTo(width, height - r); c.quadraticCurveTo(width, height, width - r, height)
        c.lineTo(r, height); c.quadraticCurveTo(0, height, 0, height - r)
        c.lineTo(0, r); c.quadraticCurveTo(0, 0, r, 0)
        c.closePath(); c.clip()
        const reach = 3 + Math.max(width, height) * progress * 0.92
        const opacity = Math.pow(1 - progress, 1.25)
        const light = c.createRadialGradient(origin.x, origin.y, 0, origin.x, origin.y, reach)
        light.addColorStop(0, Qt.rgba(0.78, 0.9, 1, 0.08 * opacity))
        light.addColorStop(0.72, Qt.rgba(0.87, 0.96, 1, 0.035 * opacity))
        light.addColorStop(1, Qt.rgba(0.87, 0.96, 1, 0))
        c.fillStyle = light; c.fillRect(0, 0, width, height)
        c.beginPath(); c.arc(origin.x, origin.y, reach * 0.78, 0, Math.PI * 2)
        c.strokeStyle = Qt.rgba(0.8, 0.93, 1, 0.29 * opacity)
        c.lineWidth = 1.25; c.stroke()
        c.restore()
    }
}
