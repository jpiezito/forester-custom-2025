# Subaru donor integration

- Legacy application: Sunnypilot `v2025.002.000`
- Subaru donor: `mpurnell1/sunnypilot` branch `subaru-quiet`, plus `mpurnell1/opendbc` branch `subaru`
- Keep 2025 driver monitoring and Qt user interface
- Legacy OpenDBC mount: `opendbc_repo/`
- Donor paths: `opendbc/car/subaru/`, `opendbc/sunnypilot/car/subaru/`, `opendbc/safety/modes/subaru.h`
- Source archives omit Git submodule gitlinks. Obtain exact revisions before treating donor OpenDBC as matched to Sunnypilot.
- No validated vehicle-ready build exists. Confirm controller/safety compatibility, run unit and Panda safety tests, bench and replay test, and retain valid driver-attention alerts.
