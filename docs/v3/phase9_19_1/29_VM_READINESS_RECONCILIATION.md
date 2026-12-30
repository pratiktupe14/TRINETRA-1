# Virtualization Discrepancy Reconciliation

- `HypervisorPresent = True` **AND** `VirtualizationFirmwareEnabled = False` explained definitively by Windows DeviceGuard:
  - **`VirtualizationBasedSecurityStatus = 2` (VBS Running)**
  - **`SecurityServicesRunning = [2]` (HVCI / Memory Integrity Running)**
- Firmware VT-x **IS enabled**; Windows masks CPUID flags (`VirtualizationFirmwareEnabled`, `VMMonitorModeExtensions`, `SecondLevelAddressTranslationExtensions`) from the root OS because VBS/HVCI owns the hypervisor layer.
- Windows 11 Home lacks Hyper-V (`vmms`), and no VirtualBox/VMware/WSL distro is installed -> **`VM_PROVIDER_UNAVAILABLE`** / **`GUEST_UNAVAILABLE`**.
