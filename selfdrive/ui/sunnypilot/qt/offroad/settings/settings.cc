/**
 * Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.
 *
 * This file is part of sunnypilot and is licensed under the MIT License.
 * See the LICENSE.md file in the root directory for more details.
 */

#include "selfdrive/ui/sunnypilot/qt/offroad/settings/settings.h"
#include <QLabel>
#include <QVBoxLayout>
#include <QHBoxLayout>
#include <QStringList>
#include <QTimer>
#include <QElapsedTimer>
#include <QFile>
#include <QJsonDocument>
#include <QJsonObject>
#include <QJsonArray>
#include <ctime>
#include <memory>
#include <vector>
#include "cereal/messaging/messaging.h"
#include "selfdrive/ui/sunnypilot/qt/offroad/settings/forester_tpms_status.h"

#include "selfdrive/ui/sunnypilot/qt/widgets/scrollview.h"
#include "selfdrive/ui/qt/offroad/firehose.h"
#include "selfdrive/ui/sunnypilot/qt/network/networking.h"

#include "selfdrive/ui/sunnypilot/qt/offroad/settings/developer_panel.h"
#include "selfdrive/ui/sunnypilot/qt/offroad/settings/device_panel.h"
#include "selfdrive/ui/sunnypilot/qt/offroad/settings/display_panel.h"
#include "selfdrive/ui/sunnypilot/qt/offroad/settings/models_panel.h"
#include "selfdrive/ui/sunnypilot/qt/offroad/settings/software_panel.h"
#include "selfdrive/ui/sunnypilot/qt/offroad/settings/sunnylink_panel.h"
#include "selfdrive/ui/sunnypilot/qt/offroad/settings/lateral_panel.h"
#include "selfdrive/ui/sunnypilot/qt/offroad/settings/longitudinal_panel.h"
#include "selfdrive/ui/sunnypilot/qt/offroad/settings/osm_panel.h"
#include "selfdrive/ui/sunnypilot/qt/offroad/settings/trips_panel.h"
#include "selfdrive/ui/sunnypilot/qt/offroad/settings/vehicle_panel.h"
#include "selfdrive/ui/sunnypilot/qt/offroad/settings/visuals_panel.h"

TogglesPanelSP::TogglesPanelSP(SettingsWindowSP *parent) : TogglesPanel(parent) {
  QObject::connect(uiStateSP(), &UIStateSP::uiUpdate, this, &TogglesPanelSP::updateState);
}

void TogglesPanelSP::updateState(const UIStateSP &s) {
  TogglesPanel::updateState(s);
}

SettingsWindowSP::SettingsWindowSP(QWidget *parent) : SettingsWindow(parent) {
  // setup two main layouts
  sidebar_widget = new QWidget;
  QVBoxLayout *sidebar_layout = new QVBoxLayout(sidebar_widget);
  panel_widget = new QStackedWidget();

  // setup layout for close button
  QVBoxLayout *close_btn_layout = new QVBoxLayout;
  close_btn_layout->setContentsMargins(0, 0, 0, 20);

  // close button
  QPushButton *close_btn = new QPushButton(tr("×"));
  close_btn->setStyleSheet(R"(
    QPushButton {
      font-size: 140px;
      padding-bottom: 20px;
      border-radius: 76px;
      background-color: #292929;
      font-weight: 400;
    }
    QPushButton:pressed {
      background-color: #3B3B3B;
    }
  )");
  close_btn->setFixedSize(152, 152);
  close_btn_layout->addWidget(close_btn, 0, Qt::AlignLeft);
  QObject::connect(close_btn, &QPushButton::clicked, this, &SettingsWindowSP::closeSettings);

  // setup buttons widget
  QWidget *buttons_widget = new QWidget;
  QVBoxLayout *buttons_layout = new QVBoxLayout(buttons_widget);
  buttons_layout->setMargin(0);
  buttons_layout->addSpacing(10);

  // setup panels
  DevicePanelSP *device = new DevicePanelSP(this);
  QObject::connect(device, &DevicePanelSP::reviewTrainingGuide, this, &SettingsWindowSP::reviewTrainingGuide);
  QObject::connect(device, &DevicePanelSP::showDriverView, this, &SettingsWindowSP::showDriverView);

  TogglesPanelSP *toggles = new TogglesPanelSP(this);
  QObject::connect(this, &SettingsWindowSP::expandToggleDescription, toggles, &TogglesPanel::expandToggleDescription);
  QObject::connect(this, &SettingsWindowSP::scrollToToggle, toggles, &TogglesPanel::scrollToToggle);

  auto networking = new NetworkingSP(this);
  QObject::connect(uiState()->prime_state, &PrimeState::changed, networking, &NetworkingSP::setPrimeType);

  // Read-only diagnostic submenus; independent of driving controls.
  auto diagnostics = new QWidget(this);
  auto diagnostics_layout = new QVBoxLayout(diagnostics);
  auto diagnostic_stack = new QStackedWidget(diagnostics);
  diagnostics_layout->addWidget(diagnostic_stack);
  auto menu = new QWidget(diagnostic_stack);
  auto menu_layout = new QVBoxLayout(menu);
  diagnostic_stack->addWidget(menu);
  auto menu_title = new QLabel(tr("Diagnostics"), menu);
  menu_title->setStyleSheet("font-size: 60px; font-weight: 600;");
  menu_layout->addWidget(menu_title);
  auto make_page = [&](const QString &name) {
    auto page = new QWidget(diagnostic_stack);
    auto layout = new QVBoxLayout(page);
    auto back = new QPushButton(tr("‹ Diagnostics"), page);
    back->setMinimumHeight(120);
    back->setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Fixed);
    back->setStyleSheet("QPushButton { text-align: left; padding: 12px 24px; background: #292929; border-radius: 15px; } QPushButton:pressed { background: #696868; }");
    layout->addWidget(back);
    QObject::connect(back, &QPushButton::clicked, page, [=]() { diagnostic_stack->setCurrentWidget(menu); });
    diagnostic_stack->addWidget(page);
    auto button = new QPushButton(name, menu);
    button->setMinimumHeight(110);
    button->setStyleSheet("text-align: left; padding: 20px; background: #292929; border-radius: 15px;");
    menu_layout->addWidget(button);
    QObject::connect(button, &QPushButton::clicked, menu, [=]() { diagnostic_stack->setCurrentWidget(page); });
    return page;
  };
  auto tpms_page = make_page(tr("1. TPMS"));
  auto tpms_layout = qobject_cast<QVBoxLayout *>(tpms_page->layout());
  auto heading = new QLabel(tr("Tire Pressure (TPMS)"), tpms_page);
  heading->setStyleSheet("font-size: 60px; font-weight: 600;");
  tpms_layout->addWidget(heading);
  auto status = new QLabel(tr("Waiting for verified vehicle data source"), tpms_page);
  status->setWordWrap(true);
  tpms_layout->addWidget(status);
  const QStringList wheels = {tr("Front left"), tr("Front right"), tr("Rear left"), tr("Rear right")};
  std::vector<QLabel *> pressure_labels;
  for (const auto &wheel : wheels) {
    auto line = new QHBoxLayout;
    line->addWidget(new QLabel(wheel, tpms_page));
    line->addStretch();
    auto pressure = new QLabel(tr("-- PSI"), tpms_page);
    pressure_labels.push_back(pressure);
    line->addWidget(pressure);
    tpms_layout->addLayout(line);
    auto details = new QLabel(tr("Battery: Unknown  |  Sensor: Unknown"), tpms_page);
    details->setStyleSheet("font-size: 34px; color: #bdbdbd;");
    details->setWordWrap(true);
    tpms_layout->addWidget(details);
  }
  auto note = new QLabel(tr("Read-only diagnostics. Battery and sensor fault status require a verified TPMS data source. Unknown does not mean healthy."), tpms_page);
  note->setWordWrap(true);
  tpms_layout->addWidget(note);
  tpms_layout->addStretch();
  auto cvt_page = make_page(tr("2. CVT Temperature"));
  auto cvt_layout = qobject_cast<QVBoxLayout *>(cvt_page->layout());
  auto cvt_heading = new QLabel(tr("CVT Fluid Temperature"), cvt_page);
  cvt_heading->setStyleSheet("font-size: 60px; font-weight: 600;");
  cvt_layout->addWidget(cvt_heading);
  auto cvt_value = new QLabel(tr("-- °F / -- °C"), cvt_page);
  cvt_value->setStyleSheet("font-size: 70px; font-weight: 600;");
  cvt_layout->addWidget(cvt_value);
  auto cvt_status = new QLabel(tr("Unavailable — transmission data source not validated"), cvt_page);
  cvt_status->setWordWrap(true);
  cvt_layout->addWidget(cvt_status);
  auto cvt_range = new QLabel(tr("Experimental: compare against a Subaru-capable scanner before using for fluid service."), cvt_page);
  cvt_range->setWordWrap(true);
  cvt_range->setStyleSheet("font-size: 34px; color: #bdbdbd;");
  cvt_layout->addWidget(cvt_range);
  cvt_layout->addStretch();
  auto battery_page = make_page(tr("3. Battery Voltage"));
  auto battery_layout = qobject_cast<QVBoxLayout *>(battery_page->layout());
  auto battery_heading = new QLabel(tr("Battery Voltage"), battery_page);
  battery_heading->setStyleSheet("font-size: 60px; font-weight: 600;");
  battery_layout->addWidget(battery_heading);
  auto battery_value = new QLabel(tr("-- V"), battery_page);
  battery_value->setStyleSheet("font-size: 90px; font-weight: 600;");
  battery_layout->addWidget(battery_value);
  auto battery_status = new QLabel(tr("Waiting for vehicle power telemetry"), battery_page);
  battery_status->setWordWrap(true);
  battery_layout->addWidget(battery_status);
  auto battery_note = new QLabel(tr("Comma supply voltage, not a direct battery-terminal measurement. Available while the device is awake."), battery_page);
  battery_note->setWordWrap(true);
  battery_note->setStyleSheet("font-size: 34px; color: #bdbdbd;");
  battery_layout->addWidget(battery_note);
  battery_layout->addStretch();
  menu_layout->addStretch();

  // Display only decoded, fresh diagnostic samples from the receive-only backend.
  auto diag_timer = new QTimer(diagnostics);
  QObject::connect(diag_timer, &QTimer::timeout, diagnostics, [=]() {
    if (!tpms_page->isVisible() && !cvt_page->isVisible()) return;
    QJsonObject samples;
    QFile file("/tmp/forester_diagnostics_live.json");
    if (file.open(QIODevice::ReadOnly) && file.size() <= 4096) {
      samples = QJsonDocument::fromJson(file.readAll()).object();
    }
    struct timespec now_ts = {};
    const bool clock_ok = clock_gettime(CLOCK_MONOTONIC, &now_ts) == 0;
    const double now = now_ts.tv_sec + now_ts.tv_nsec / 1e9;
    const auto fresh = [&](const QJsonObject &sample, double limit) {
      if (!clock_ok || !sample.value("sample_monotonic").isDouble()) return false;
      const double age = now - sample.value("sample_monotonic").toDouble();
      return age >= 0 && age <= limit;
    };
    const auto tp = samples.value("tpms").toObject();
    const auto pressures = tp.value("psi").toArray();
    bool tp_valid = fresh(tp, 45) && tp.value("source").toString() == "753/1022" && pressures.size() == 4;
    for (int i = 0; i < 4 && tp_valid; ++i) {
      const double psi = pressures.at(i).toDouble(-1);
      tp_valid = pressures.at(i).isDouble() && psi >= 0 && psi <= 51;
    }
    for (int i = 0; i < 4; ++i) {
      pressure_labels.at(i)->setText(tp_valid ? QString::number(pressures.at(i).toDouble(), 'f', 1) + " PSI" : tr("-- PSI"));
    }
    status->setText(tp_valid ? tr("Received TPMS response — experimental wheel mapping") :
                    tr("No fresh TPMS diagnostic response on visible CAN"));
    const auto cv = samples.value("cvt").toObject();
    const int raw = cv.value("raw").toInt(-1);
    if (fresh(cv, 5) && cv.value("source").toString() == "7E1/1017" && raw >= 0 && raw <= 255) {
      const double celsius = raw - 50;
      cvt_value->setText(QString("%1 °F / %2 °C").arg(celsius * 1.8 + 32, 0, 'f', 1).arg(celsius, 0, 'f', 0));
      cvt_status->setText(tr("Received CVT response — compare with reference scanner"));
    } else {
      cvt_value->setText(tr("-- °F / -- °C"));
      cvt_status->setText(tr("No fresh CVT diagnostic response on visible CAN"));
    }
  });
  diag_timer->start(1000);

  // Use the existing published power telemetry; never send CAN requests.
  auto battery_sm = std::make_shared<SubMaster>(std::vector<const char *>{"peripheralState"});
  auto battery_timer = new QTimer(battery_page);
  auto last_sample = std::make_shared<QElapsedTimer>();
  QObject::connect(battery_timer, &QTimer::timeout, battery_page, [=]() {
    battery_sm->update(0);
    if (battery_sm->updated("peripheralState")) last_sample->restart();
    if (!battery_page->isVisible()) return;
    if (!last_sample->isValid() || last_sample->elapsed() > 5000 ||
        !battery_sm->allAliveAndValid()) {
      battery_value->setText(tr("-- V"));
      battery_status->setText(tr("Power telemetry unavailable or stale"));
      return;
    }
    const auto state = (*battery_sm)["peripheralState"].getPeripheralState();
    const auto mv = state.getVoltage();
    if (state.getPandaType() == cereal::PandaState::PandaType::UNKNOWN || mv < 6000 || mv > 20000) {
      battery_value->setText(tr("-- V"));
      battery_status->setText(tr("No valid 12V supply reading"));
      return;
    }
    battery_value->setText(QString::number(mv / 1000.0, 'f', 2) + " V");
    battery_status->setText(tr("Live Comma supply voltage"));
  });
  battery_timer->start(1000);

  QList<PanelInfo> panels = {
    PanelInfo("   " + tr("Device"), device, "../../sunnypilot/selfdrive/assets/offroad/icon_home.svg"),
    PanelInfo("   " + tr("Network"), networking, "../assets/icons/network.png"),
    PanelInfo("   " + tr("sunnylink"), new SunnylinkPanel(this), "../assets/icons/wifi_strength_full.svg"),
    PanelInfo("   " + tr("Toggles"), toggles, "../../sunnypilot/selfdrive/assets/offroad/icon_toggle.png"),
    PanelInfo("   " + tr("Software"), new SoftwarePanelSP(this), "../../sunnypilot/selfdrive/assets/offroad/icon_software.png"),
    PanelInfo("   " + tr("Models"), new ModelsPanel(this), "../../sunnypilot/selfdrive/assets/offroad/icon_models.png"),
    PanelInfo("   " + tr("Steering"), new LateralPanel(this), "../../sunnypilot/selfdrive/assets/offroad/icon_lateral.png"),
    PanelInfo("   " + tr("Cruise"), new LongitudinalPanel(this), "../assets/icons/speed_limit.png"),
    PanelInfo("   " + tr("Visuals"), new VisualsPanel(this), "../../sunnypilot/selfdrive/assets/offroad/icon_visuals.png"),
    PanelInfo("   " + tr("Display"), new DisplayPanel(this), "../../sunnypilot/selfdrive/assets/offroad/icon_display.png"),
    PanelInfo("   " + tr("OSM"), new OsmPanel(this), "../../sunnypilot/selfdrive/assets/offroad/icon_map.png"),
    PanelInfo("   " + tr("Trips"), new TripsPanel(this), "../../sunnypilot/selfdrive/assets/offroad/icon_trips.png"),
    PanelInfo("   " + tr("Vehicle"), new VehiclePanel(this), "../../sunnypilot/selfdrive/assets/offroad/icon_vehicle.png"),
    PanelInfo("   " + tr("Diagnostics"), diagnostics, "../../sunnypilot/selfdrive/assets/offroad/icon_vehicle.png"),
    PanelInfo("   " + tr("Firehose"), new FirehosePanel(this), "../../sunnypilot/selfdrive/assets/offroad/icon_firehose.svg"),
    PanelInfo("   " + tr("Developer"), new DeveloperPanelSP(this), "../assets/icons/shell.png"),
  };

  nav_btns = new QButtonGroup(this);
  for (auto &[name, panel, icon] : panels) {
    QPushButton *btn = new QPushButton(name);
    btn->setCheckable(true);
    btn->setChecked(nav_btns->buttons().size() == 0);
    btn->setIcon(QIcon(QPixmap(icon)));
    btn->setIconSize(QSize(70, 70));
    btn->setStyleSheet(R"(
      QPushButton {
        border-radius: 20px;
        width: 400px;
        height: 98px;
        color: #bdbdbd;
        border: none;
        background: none;
        font-size: 50px;
        font-weight: 500;
        text-align: left;
        padding-left: 22px;
      }
      QPushButton:checked {
        background-color: #696868;
        color: white;
      }
      QPushButton:pressed {
        color: #ADADAD;
      }
    )");
    btn->setSizePolicy(QSizePolicy::Preferred, QSizePolicy::Expanding);
    nav_btns->addButton(btn);
    buttons_layout->addWidget(btn, 0, Qt::AlignLeft | Qt::AlignBottom);

    const int lr_margin = (name != ("   " + tr("Network"))) ? 50 : 0;  // Network panel handles its own margins
    panel->setContentsMargins(lr_margin, 25, lr_margin, 25);

    ScrollViewSP *panel_frame = new ScrollViewSP(panel, this);
    panel_widget->addWidget(panel_frame);

    QObject::connect(btn, &QPushButton::clicked, [=, w = panel_frame]() {
      btn->setChecked(true);
      panel_widget->setCurrentWidget(w);
    });
  }
  sidebar_layout->setContentsMargins(50, 50, 25, 50);

  // main settings layout, sidebar + main panel
  QHBoxLayout *main_layout = new QHBoxLayout(this);

  // add layout for close button
  sidebar_layout->addLayout(close_btn_layout);

  // add layout for buttons scrolling
  ScrollViewSP *buttons_scrollview = new ScrollViewSP(buttons_widget, this);
  sidebar_layout->addWidget(buttons_scrollview);

  sidebar_widget->setFixedWidth(500);
  main_layout->addWidget(sidebar_widget);
  main_layout->addWidget(panel_widget);

  setStyleSheet(R"(
    * {
      color: white;
      font-size: 50px;
    }
    SettingsWindow {
      background-color: black;
    }
    QStackedWidget, ScrollViewSP {
      background-color: black;
      border-radius: 30px;
    }
  )");
}
