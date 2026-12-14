import QtQuick
import Quickshell.Io
import qs.Commons
import qs.Commons as Commons
import qs.Ui

BarWidget {
  id: root
  moduleName: "mba.status"
  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight
  property string sample: ""
  property bool live: true
  readonly property var values: sample.trim().slice(0, 80).split(" ")
  readonly property string profile: ["balanced", "performance", "saver"].includes(values[3]) ? values[3] : "unknown"

  function reading(index, divisor, limit) {
    const value = values[index] || ""
    if (!/^[0-9]{1,6}$/.test(value) || Number(value) > limit) return "—"
    return Commons.I18n.formatNumber(Math.round(Number(value) / divisor))
  }

  Commons.Translations { id: strings; directory: Qt.resolvedUrl("i18n") }
  Process {
    id: reader
    command: ["/bin/bash", decodeURIComponent(Qt.resolvedUrl("sample.sh").toString().replace(/^file:\/\//, ""))]
    stdout: StdioCollector { onStreamFinished: if (root.live) root.sample = text.slice(0, 80) }
  }
  Timer {
    interval: 8000
    running: root.live && root.visible
    repeat: true
    triggeredOnStart: true
    onTriggered: if (!reader.running) reader.running = true
  }
  WidgetButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: root.reading(0, 1000, 125000) + "°"
    tooltipText: strings.t("details")
      .arg(root.reading(0, 1000, 125000)).arg(root.reading(1, 1, 10000))
      .arg(root.reading(2, 1, 100)).arg(strings.t(root.profile))
  }
}
