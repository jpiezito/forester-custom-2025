# Forester dual-slot inventory

Standalone Python 3 read-only prototype. Reports the running AGNOS version, boot-slot indicator, and /data mount information if exposed by the running OS. The other partition's OS and application isolation are deliberately unknown until verified independently. No reboot, slot writes, application installs, or auto-start changes.

Run the local inventory with Python 3, or use its --html option to produce a static screen preview. The artifact is a diagnostic bundle, not a device installer or operational dual-boot selector. The existing 13.1 and 19.9 branches and installers are unchanged.

Unit tests use synthetic inputs; device and touchscreen behavior remain unverified.
