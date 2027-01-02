# Acer One 8 T4-82L — Common 4.19 Kernel

## Active checkpoint, 2027-01-01, Stock Android 10 target (candidate #58)

Plan updated: focus on getting the common 4.19.325 kernel (`e92e0d1ef`, which includes all #51–#57 EINT, USB, SMI, CMDQ, display PWM/clock, and legacy MT6761 TRNG fixes) booting on **Stock Android 10** (`Acer_20211209`, SDK 29) first on the 2/32 GB tablet before returning to LOS 23.

### TWRP inspection & Test #58 result (2027-01-01, 2/32)

- Connected in TWRP (`0123456789ABCDEF`, `twrp_T482L`, `Linux 4.9.190+ #2`), `MemTotal: 1973736 kB` (2/32 GB).
- Verified `/system_root/system/build.prop`: `ro.build.display.id=Acer_20211209`, `ro.build.version.release=10`, `ro.build.version.sdk=29`, `ro.product.model=Acer One 8 T4-82L`.
- Verified `/vendor/etc/fstab.mt6761` & `fstab.mt8766`: `/metadata` (`md_udc`, `ext4`) and `/data` (`ext4`, `fileencryption=aes-256-xts`).
- Verified `/vendor/lib/modules/`: 8 stock 4.9 `.ko` modules (`bt_drv.ko`, `fmradio_drv.ko`, `fpsgo.ko`, `gps_drv.ko`, `met.ko`, `wlan_drv_gen4m.ko`, `wmt_chrdev_wifi.ko`, `wmt_drv.ko`).
- Pulled `/dev/block/by-name/boot` (`/dev/block/mmcblk0p30`) to `stock/stock-a10-boot.img` (`22e4e742...`); `unpack_bootimg` showed it still held the LOS 23 (`os_version: 16.0.0`, `2026-02`) boot image. Repacked #58 from `stock/stock-boot.img` (`fa2aa2d0...`) into `t482l-2gb-test58-boot.img` (`13,342,720` B, SHA-256 `f8217dfdde39c0ec2fa08507d2c94c96bccfcd64ca790ff6f983690ab2cee8ff`) and flashed via `twrp-test.sh flash 58`.
- **Test #58 hardware result (`logs-test58-bZDPicA8`):** Tablet turned off at `~9.78 s` without a kernel panic or `kernel_restart`. `console-ramoops-2` confirmed `mt67xx_rng` (`registered GET_RND (legacy=1)`), `eint initialized irq=15`, `disp_probe_1`/`mtkfb_probe`, `mmcblk0` + `userdata` mount, and `TEEI BOOT Stage1 Completed` -> `TEEI BOOT CMD Buffer Created` (`7.578 s`), where `teei_daemon` stopped in `switch_to_t_os_stages2()` while `vendor.keymaster-3-0` / `vold` waited. `mt_usb 11200000.usb0` failed probe (`USB PHY lookup failed: -19`) because the stock 4.9 DTB lacks `phys` and uses `mode = <2>` instead of `dr_mode`, leaving `is_usb_rdy()` false and causing `mt6370_pmu_charger` to loop on `CDP block`.
- **Test #59 USB legacy DT fix & result (`logs-test59-F0IbzPc1`):** Updated `drivers/misc/mediatek/usb20/mt6765/usb20.c` and `usb20_host.c` to treat missing `phys` (`-ENODEV`/`-ENOENT`) as `NULL` (guarding `phy_*` calls) and fall back to the legacy `mode` DT property when `dr_mode` is absent. `mt_usb_probe` succeeded (`get dr_mode: 3`, `musb_probe mac=..., irq=89`). `teei_daemon` progressed through `TEEI BOOT Stage2 Completed` (`9.772 s`), `TEEI BOOT Service1 Inited`, `TEEI NEW CAPI Inited`, `TEEI BOOT Keymaster Unlocked`, `TEEI BOOT Decrypt Unlocked`, and `TEEI BOOT Service2 Inited` (`9.790 s`), then the tablet reset to recovery at `~9.8 s` without a kernel panic.
- **Test #60 watchdog DT fix & result (`logs-test60-rcvRnpDZ`):** Added `"mediatek,toprgu"` to `mtk_wdt_dt_ids[]` in `drivers/watchdog/mtk_wdt.c`, repacked `t482l-2gb-test60-boot.img` (`13,340,672` B, SHA-256 `4723bb622dd3f0658c1d876fdb7afc1670370fd471850066abfaba8cdf4afb81`), and flashed via `twrp-test.sh flash 60`.
  - **Result:** The `~9.8 s` hardware watchdog reset is fixed (boot ran past `15.2 s`), and `teei_daemon` completed `TEEI BOOT Load TEES Completed`, `TEEI_BOOT_OK` (`8.261 s`), and `[vendor.soter.teei.init]=[INIT_OK]` (`8.462 s`).
  - **Test #61 diagnostic result (`logs-test61-vb3ca43u`):** Temporary `pr_info` in `ut_keymaster.c` (subsequently reverted) showed `vendor.keymaster-3-0` opened `/dev/ut_keymaster` (`uid=9999`), entered `keymaster_ioctl(0x5402)` at `7.430 s`, woke up at `9.920 s` when `TEEI BOOT Keymaster Unlocked` ran, and `send_keymaster_command()` returned `-65528` (`0xffff0008` / `TEEC_ERROR_ITEM_NOT_FOUND`) because `t_os_load_image()` (loading the Keymaster TA) did not finish until `10.222 s` (`TEEI_BOOT_OK`).
  - **Test #62 result (`logs-test62-5XB4uUZg`):** `TEEI_BOOT_OK` (`10.010 s`) and `INIT_OK` (`10.018 s`) succeeded, but `vendor.keymaster-3-0` woke up at `10.010 s` (before `teei_daemon` finished `tz_load_drv_by_str` and returned to userspace to serve `/vendor/thh/ta/`) and still exited with status `1` at `10.019 s`.
  - **Test #63 & #64 result (`logs-test63-e6Myzjp8`, `logs-test64-9swjij6x`):** `send_keymaster_command()` still returned `-65528` (`TEEC_ERROR_ITEM_NOT_FOUND`). Temporary `pr_err` in `tee_client_api.c` (subsequently reverted) showed `filp_open("/dev/tee0"..."/dev/tee9")` failed with `-2` (`-ENOENT`) for both `teei_daemon` and `vendor.keymaster-3-0`. Root cause: `soter_driver_init()` runs at `device_initcall` before `teei_new_capi_init()` populates `reserved_mem` from `soter_capi_pa`, so `soter_config_shm_memremap()` returned `-EINVAL` and `/dev/tee0` was never registered.
  - **Test #65 & #66 result (`logs-test65-GiJfQif0`, `logs-test66-J7Xzgg5m`):** `send_keymaster_command()` still returned `-65528` (`0xffff0008`), and `#66` stayed alive on the splash screen for `312 s` waiting on `android.hardware.keymaster@3.0::IKeymasterDevice/default`. Inspected `teei/300/tee/Makefile` vs 4.9 and found `tee_core.o`, `tee_shm.o`, and `tee_shm_pool.o` had been dropped in favor of mainline `drivers/tee/tee_core.c`, which lacks `TEE_IOC_SET_HOSTNAME` and `ctx->hostname` (causing `teec_open_dev()` to fail `TEE_IOC_SET_HOSTNAME` with `-EINVAL` once `/dev/tee0` existed).
  - **Test #67 result (`logs-test67-TqNAOzm6`):** `TEEI_BOOT_OK`, `vendor.keymaster-3-0`, `vold` (`enablefilecrypto`), and `post-fs-data` all passed! Userspace (`surfaceflinger`, `vendor.gralloc-2-0`, `android.hardware.graphics.allocator@2.0`) started and ran to `613 s`, but remained on the splash screen because `PVRSRVDeviceOpen` failed with `Driver already in bad state`. Inspected `drivers/base/firmware_loader/main.c`: `CONFIG_FW_LOADER_USER_HELPER` is disabled and `fw_path[]` does not include `/vendor/firmware` (where Stock A10 stores `rgx.fw`), while `stock-boot.img` lacks `firmware_class.path=/vendor/firmware`.
  - **Test #68 result (`logs-test68-yGLkhVDN`):** `/vendor/firmware/rgx.fw` loaded, and `PVR_K` reported `RGXGetFWImageAllocSize: FW page size mismatch (expected: 4096, found: 0)` because Stock A10's `rgx.fw` and `libsrv_um.so` are DDK `1.11@5425693` (from 4.9 `m1.11ED5425693`), whereas 4.19 was building `m1.15ED6070602`.
  - **Test #69 result (`logs-test69-kxnLsUkJ`):** `PVR_K` (`m1.11ED5425693`) initialized with zero errors! `vendor.gralloc-2-0`, `surfaceflinger`, `zygote` (`boot_progress_start` at `11.265 s`), and `system_server` (`SysServerInit_START` at `17.538 s`) all started. At `58.624 s` CPU 0 hit a 21 s `rcu_preempt` stall in `smp_call_function_many` (triggering the `[wdtk]` watchdog reset at `~61 s`) while `mt6358_irq_sp_handler` was in a 228,249-callback IRQ storm on unmapped `chrdet` (`hwirq=53`, `Reg[0x91a]=0x20`, `type=0`) left enabled by LK.
  - **Test #70 result (`logs-test70-jRlSKIWi`):** Ran to `261.5 s` (`zygote` and `system_server` started, no `rcu_preempt` stall), but `mt6358_irq_sp_handler` still had a 447,222-callback storm on `pwrkey`/`chrdet` (`Reg[0x91a]=0x21`) paired with `pmic_ipi_write_to_sspm ap_ret=-101`. Root cause: `mt6397_probe()` in `drivers/mfd/mt6397-core.c` unconditionally called `mt6358_ipi_init(pmic)`, overwriting `pwrap`'s direct `regmap` with `regmap_pmic_ipi_bus` (SSPM IPI, unsupported on MT6761), so every PMIC `regmap_write`/`regmap_update_bits` (including IRQ clear/mask and regulator writes) failed with `-101`.
  - **Test #71 result (`logs-test71-nJa9K3SK`, `a5451eefc`):** Skipped `mt6358_ipi_init(pmic)` for `"mediatek,mt_pmic"` in `drivers/mfd/mt6397-core.c`, keeping `pwrap`'s direct `regmap`. Verified: zero `mt6358_irq_sp_handler` storm and zero `pmic_ipi_write_to_sspm` errors; `surfaceflinger`, `zygote`, and `system_server` stayed up for the full `385 s` log. However, `vendor.audio-hal-2-0` segfaulted (`signal 11`) every `5 s` (taking `audioserver` down), and `vendor.vibrator-1-0`, `fuelgauged`, and `wfca` exited repeatedly.
  - **Root cause for `#72` (PMIC AUXADC, Audio Codec, Vibrator, Fuel Gauge):** Stock A10 (4.9) DTB lacks 4.19's `mt635x-auxadc` child nodes and `io-channels`/`mediatek,pwrap-regmap`/`pmic-hp-efuse` properties on `mt6357-sound`/`mt6357-gauge`/`mt6357-charger-type`. Consequently `mt635x-auxadc` failed probe (`auxadc_parse_dt fail, ret=-22`), leaving `mt6357-sound`, `mt6357-gauge`, and `mt6357-charger-type` permanently deferred (so no ALSA card registered for `vendor.audio-hal-2-0` and no gauge device existed for `fuelgauged`). In addition, `CONFIG_MTK_VIBRATOR` and `CONFIG_MTK_BATTERY` were disabled in `acer_t482l_defconfig`.
    - `drivers/iio/adc/mt635x-auxadc.c`: added default `mt6357` channel definitions and `iio_map_array_register(mt6357_default_maps)` fallback when DT child nodes are absent.
    - `sound/soc/mediatek/codec/mt6357/mtk-soc-codec-6357.c`: fall back to parent `mt6397->regmap` when `mediatek,pwrap-regmap` is absent and treat missing `pmic-hp-efuse` (`-ENOENT`/`-ENODEV`) as `efuse_val=0`.
    - `drivers/misc/mediatek/vibrator/Makefile` + `arch/arm64/configs/acer_t482l_defconfig`: mapped `CONFIG_MACH_MT6761` to `vibrator/mt6765/` and enabled `CONFIG_MTK_VIBRATOR=y` and `CONFIG_MTK_BATTERY=y`.
  - **Test #72 result (`logs-test72-TI5Kg6T1`, `fd096ae78`):** `vendor.vibrator-1-0` stayed up and `mt6357-sound` reached the `pmic-hp-efuse` fallback, but `mt635x-auxadc` still failed (`ret=-22`) because `of_device_get_match_data(&pdev->dev)` returned `NULL` when `pdev->dev.of_node` was `NULL`, leaving `mt6357-gauge` deferred (`Couldn't get bat_psy`), `vendor.audio-hal-2-0` segfaulting, and the tablet turning off at `~31 s`.
  - **Fix for `#73`:** Set `adc_dev->info = &mt6357_info` in `mt635x_auxadc_probe()` when `adc_dev->info == NULL` and `chip->chip_id == MT6357_CHIP_ID`.
  - **Test #73 result (`logs-test73-OviG2seh`, `64c2cccf3`):** `mt635x-auxadc` (`mt635x_auxadc_probe done`, `VCDT` reads working) and `mt6357-sound` both probed! However, `mtk-soc-codec-6357.c` only called `dev_set_name(&pdev->dev, "%s", MT_SOC_CODEC_NAME)` inside `if (pdev->dev.of_node)`, so the codec stayed named `mt6357-sound` instead of `mt-soc-codec` and `11220000.audio` still failed with `CODEC DAI mt-soc-codec-tx-dai not registered`. Also `mt6357_gauge_probe` still deferred because `mtk_gauge` has a Stock DTBO node whose `dev_name` does not match `"mt6357-gauge"` in `mt6357_default_maps`, leaving `bat_psy` unregistered (`healthd: battery none chg=u`) and causing shutdown at `~31 s`.
  - **Fix for `#74`:** Moved `dev_set_name(&pdev->dev, "%s", MT_SOC_CODEC_NAME)` out of `if (pdev->dev.of_node)` in `sound/soc/mediatek/codec/mt6357/mtk-soc-codec-6357.c`, and added `iio_channel_get(NULL, name)` fallback in `drivers/power/supply/mt6357-gauge.c`.
  - **Test #74 result (`logs-test74-gRUpZuTn`, `bfed05f74`):** All 34 audio DAI links mapped (`mt-soc-codec-tx-dai <-> mt-soc-dl1dai-driver` etc.) and `HPOFS_CAL` AUXADC reads worked! However, `mt6357_gauge_probe+0xbc` oopsed (`0x0000000000000008`) inside `deferred_probe_work_func` when probing the Stock DTBO's top-level `mtk_gauge` node (whose `pdev->dev.parent` has `drvdata == NULL`), wedging `deferred_probe_work_func` and stalling boot on the splash screen.
  - **Fix for `#75`:** Return `-ENODEV` in `mt6357_gauge_probe()` if `dev_get_drvdata(pdev->dev.parent)` or its `regmap` is `NULL`, so only the `mt6397-core` MFD child probes.
  - **Test #75 result (`logs-test75-NEezWMvr`, `7b129d8f2`):** `vendor.audio-hal-2-0` and `audioserver` stayed up with zero crashes (`audio@5.0-servi` / `APM_AudioPolicyManager` active), and `vendor.vibrator-1-0` remained up. However, all `mt6357_gauge_probe` calls printed `no parent mt6397_chip, skipping` (`expdb.bin`), so `bat_psy` never registered (`Couldn't get bat_psy`, `healthd: battery none chg=u`), `fuelgauged` exited with status `0`, and the tablet turned off at `~31.2 s` (consistent with `CONFIG_MTK_BATTERY=y` / `mtk_battery` shutdown when `bat_psy` is missing; `#72`, `#73`, `#75` all turned off at `~31 s`, whereas `#71` without `CONFIG_MTK_BATTERY` stayed up `385 s`).
  - **Root cause & fix for `#76` (`mt6357-gauge` MFD name mismatch):** `mt6397-core.c` registers the MFD cell as `"mt6357-gauge"` (hyphen), whereas `drivers/power/supply/mt6357-gauge.c` had `.name = "mt6357_gauge"` (underscore) and no `.id_table`. Because the Stock 4.9 DTB lacks a `mediatek,mt6357-gauge` child node under `mt-pmic`, the MFD cell had `of_node == NULL` and never matched `mt6357_gauge_driver`. Added `mt6357_gauge_id[]` (`"mt6357-gauge"`, `"mt6357_gauge"`) as `.id_table` on `mt6357_gauge_driver`, and guarded `enable_gauge_irq()`/`disable_gauge_irq()` in `drivers/power/supply/mtk_battery.c` against `irq_no <= 0` / `desc == NULL` when `pmic->irq_domain` is absent.
  - **Test #76 result (`logs-test76`):** Stayed up `410+ s` (no 31 s cutoff), `battery_thread` ran, and `system_server` started (`SysServerInit_START`), then got stuck on splash: `vendor.gralloc-2-0` exited with status `1` every `60 s` (triggering `restart surfaceflinger` + `system_server` watchdog), `wfca` exited with status `1` every `5 s`, and `audio@5.0-servi` flooded `console-ramoops-2` at `13.05 s` with ~30 `clk_core_disable+0x1ec/0x22c` (`ifr_audio26m already disabled`) warnings in `AudDrv_Clk_Off()`, overwriting `0 s – 13 s` of `console-ramoops-2`.
  - **Fix for `#77` (audio clock disable imbalance):** Added `clk_enabled` tracking (`aud_clk_disable()`) in `sound/soc/mediatek/mt6765/mtk-auddrv-clk.c` so `AudDrv_Clk_Off()` only calls `clk_disable()` on clocks actually enabled by `aud_clk_enable()`.
  - **Test #77 result (`logs-test77`):** Zero `clk_core_disable` warnings (`0 s – 31.45 s` captured cleanly). `mt6357_gauge_probe: done` succeeded (`0.617 s`) and `healthd` found `/sys/devices/platform/mt-pmic/mt6357-gauge/power_supply/battery/`, but reported `l=-1 v=4333` (`battery_thread` had `soc:0 uisoc:0` because Stock A10's 4.9 `fuelgauged` failed netlink `not correct MTKFG netlink packet!` and `of_node == NULL` lacked DT battery tables), `charger_thread` still logged `Couldn't get bat_psy` (looking up `"gauge"` by DT phandle), and the tablet powered off at `31.451 s`.
  - **Fix for `#78` (`bat_psy` fallback + voltage-based SOC fallback):** Extracted `mtk_charger_get_bat_psy()` in `drivers/power/supply/mtk_charger_intf.c` (and updated `drivers/power/supply/mtk_charger.c`) to fall back to `power_supply_get_by_name("battery")` when the `"gauge"` DT phandle is absent; added a `3400–4200 mV` linear fallback (`1–100%`) in `drivers/power/supply/mtk_battery.c` `POWER_SUPPLY_PROP_CAPACITY` when `bs_data->bat_capacity < 0`.
  - **Test #78 result (`logs-test78`):** `healthd` reported `battery l=100 v=4315` and `charger_thread` read `get_battery_temperature:14`, `get_battery_voltage:4304`, `get_uisoc:100`, `is_battery_exist:1` cleanly. Tablet still powered off at `30.945 s` without `[wdtk] kick watchdog` running at `16 s`.
  - **Test #79 (`logs-test79`, temporary `pr_emerg` in `regulator_late_cleanup()`, reverted):** `regulator_late_cleanup()` did not disable any regulator, and the tablet survived past `31 s` to `46.956 s`. `[wdtk] kick watchdog` ran once at `16.052 s` on CPU 3, then `init`, `CDP block`, and `watchdogd` stopped scheduling after `16.968 s` (right after `swapper/3` `mcdi` log) while only CPU 1 kept running until the 30 s hardware WDT (`toprgu`) fired (`16.052 + 30 ≈ 46.95 s`; confirmed `[sys.boot.reason]=[watchdog]`). Root cause hypothesis: `cpuidle` / `MCDI` on 4.19 is dropping `hrtimer` wakeups on idle CPUs with the Stock 4.9 DTB.
  - **Test #80 (`t482l-2gb-test80-boot.img` with `cpuidle.off=1`):** User reported the tablet stayed up and got stuck on the boot screen (did not power off at 31 s / 47 s, consistent with `cpuidle`/`MCDI` dropping `watchdogd` timer wakeups; `pstore` logs for `#80` were not pulled). Next: pull `pstore` logs if needed, make the `cpuidle`/`MCDI` fix permanent in config/driver, and investigate the `vendor.gralloc-2-0` 60 s exit (`#76`) causing the boot-screen hang.
  - **Test #71 PMIC regmap fix:** Skipped `mt6358_ipi_init(pmic)` when `mt-pmic` matches `"mediatek,mt_pmic"` in `drivers/mfd/mt6397-core.c`, keeping `pwrap`'s direct `regmap`. Building `#71`.

## Historical checkpoint, 2026-12-30, LOS 23 candidate #57

Latest completed boot test is #56 on the 2/32 tablet. Earlier plans and checkpoints below are
historical. Common base `53221d5be`, donor `3238d420c`, 4.9 reference
`ff358b0f0`. Both panels share one defconfig. Preserve each tablet's own
ramdisk and DTB. RAM size is not a verified panel identifier.

### Test #57 prepared for the current LOS 23 build, 2/32

The target is now LineageOS 23 (Android 16, SDK 36). The tester manages
the parallel 6.5 ROM build. Leave that checkout untouched. Only the 2/32
image is prepared. Neither variant has a confirmed full boot on 4.19.

- Target server build BP2A.250805.005/eng.u50074 (device 3e5a12e) differs
  from installed eng.chosu. The observed run stopped before packaging on a
  ccache path error. Packed a private copy of its staged first-stage init
  and both fstabs with that run's mkbootfs, node list, gzip and boot v2
  recipe. Preserved Android 16, patch level 2026-02, firmware path, ramoops
  and development-only permissive SELinux. Paired this with the reviewed
  2/32 stock DTB for 4.19. Both LOS fstabs retain ext4 fileencryption=aes-256-xts.
  No userdata or metadata changes. Compare the final ramdisk and establish
  a matching LOS 6.5 baseline first.
- MT6761 legacy mediatek,trng uses the GET_RND function and magic from
  4.9. Reject zero/error and repeated startup samples. Automatic entropy
  credit defaults to off for that binding. Verify registered GET_RND
  (legacy=1) and prng_seeder on hardware. This is separate from Keymaster.
- Connectivity b73770f rejects kernels below 5.4 at SDK 36. The separate
  tools/testing/t482l/los23-netbpfload.patch applies at the root of
  packages/modules/Connectivity. It allows T482L userdebug on SDK 36 with
  64-bit 4.19.325+ in the 4.19 series. Retains real version checks for BPF
  features and program load failures. Verified git apply --check and an
  isolated ARM64 compile with the build's Soong flags. Not applied to LOS.
  The ROM needs a rebuilt tethering APEX for this change to take effect.
  Check bpf.progs_loaded, netd and bpfloader. Verify SurfaceFlinger and
  display nodes since LOS expects DRM card1 and 4.19 uses MTK framebuffer.
- Ten-job build passed. Checked #57 banner, gzip, both panel symbols, eight
  EINT cases, kernel, DTB and ramdisk byte comparisons and exact reproduction
  of #56. Existing dependency, section mismatch and duplicate export warnings
  remain. Boot image is 14,366,720 bytes with SHA256
  a4df61b20f6cd4e8c38dfe438e095b667a5d4bf1f29dca169d5d9734cb723a77.
  Staged ramdisk SHA256 is
  06178c015c4d7b1e5f09c422c9e39810630a1d87bddd734e4a5216d15a7405cd.
  Repack from the completed unsigned LOS boot image with

      tools/testing/t482l/repack.py --los23-2gb stock-boot.img boot.img Image.gz t482l-2gb-test57-boot.img

Use TWRP as described below with 57. The repository copy of twrp-test.sh
saves logs locally unless T482L_LOG_DEST is set to an scp destination. The
existing PC copy still uploads automatically. Flash mode backs up boot and
logs, then clears expdb and pstore before every test.

### Test #56 result and corrected ROM history, 2/32

TWRP saved flash-test56-wV72LlYj, cleared pstore and expdb and verified
#56. In logs-test56-6Glqr7jB, console-ramoops-2 shows framebuffer probe
completed at 0.456 s, second-stage init at 4.527 s, prng_seeder failing
hwrng.read_exact at 5.852 s and ext4 mmcblk0p38 mounted at 7.461 s.
At 7.581 s vold failed createOperation (-33), decryptWithKeystoreKey and
enablefilecrypto. Pmsg reports software Keymaster and INVALID_KEY_BLOB.
Shutdown followed, ending in SYS_DIS MTCMOS BUS hang at 8.857 s. No final
reboot target captured here. #53 did request recovery. Probe completion
alone does not confirm a working screen.

The tester reports stock Android 10 booted with 4.9 and userdata survived
a later LineageOS 23 development flash built for Linux 6.5. TWRP confirms
both mounted system and vendor are Android 16 SDK 36, BP2A.250805.005,
eng.chosu. Both vendor fstabs specify ext4 latemount and fileencryption=aes-256-xts.
The Android 10 boot ramdisk used for #51–56 instead contains encryptable=
pointing to metadata. The active fstab source is unconfirmed. The local
Lineage device tree (3e5a12e) packages Keymaster 4.0. Old key incompatibility
is plausible. There is no successful 4.9 baseline for this mixed installation.

Preserve data and metadata. Verify matching LOS 23 with its own 6.5 boot first. Track RNG and shutdown
separately. Neither variant has a confirmed full common-kernel boot yet.

Both hardware RNG drivers are built in. The stock 2/32 DTB advertises
mediatek,trng at 0x1020f000, while the drivers match mediatek,mt67xx-rng
and mediatek,mt7623-rng. Verify firmware support before changing bindings.

### Encryption follow-up from #53, 2/32

Pmsg reports Keymaster 4.0 at SOFTWARE security level. Keystore2 found no
secure provider and used software with an emulation wrapper. Beginning a
key operation returned INVALID_KEY_BLOB (-33). The console confirms vold
failed enablefilecrypto before recovery. Both #53 and #56 have EXT4 and FS
encryption enabled. This does not establish which provider created the
existing key or prove a TEE fault, damaged data or a wrong PIN. Compare
installed system/vendor build properties and Keymaster startup on the same
installation with a known-working boot. Preserve userdata and metadata.

### Test #55 flash, 2/32

TWRP saved the previous boot image and logs on the PC in
`flash-test55-hiV3hODV`. The image checksum, expdb reset, pstore clear
and boot readback passed.

### Test #55 result and #56 PWM clock fix, 2/32

~/logs-test55-EsCIQxb6/pstore/console-ramoops-2 identifies #55. Mailbox
registration succeeded and channels 0 through 15 registered. The request
for index 16 returned -19, then CMDQ reported a 16-thread pool and completed
probe. disp_probe_1 ended at 0.440421 s. After framebuffer allocation,
APMIXED and TOPCKGEN lookup failed. At 0.443948 s disp_pwm_set_pwmmux
read 0x80 via a null base during mtkfb_probe. Kernel panic before userspace.
The other console records the prior shell reboot. Expdb matches the empty
signature image. Panel output and #53 encryption failure remain untested.

#56 keeps modern lookups first, then tries mediatek,topckgen and
mediatek,apmixed for MT6761, matching stock DT and 4.9. Release node
references and propagate mux mapping errors before register access.
Built with KBUILD_BUILD_VERSION=56 and the same 2/32 repack. Verified
both changed objects, #56 banner, gzip, panel symbols, stock ramdisk and
DTB. Eight EINT checks and 16 mocked mux cases passed. The temporary
mock emitted a pointer-type warning in its fake node lookup. Modpost
still reports one section mismatch. Awaiting hardware test of mtkfb.

- ~/t482l-build/t482l-2gb-test56-boot.img (13,340,672 bytes)
- SHA-256 343527affcd4c87bbcfec8257a0b2b2f3f3d3a648c7cbf0c4d67daf347609d9b

### Test #54 hardware result and #55 CMDQ test, 2/32

The #54 console-ramoops-2 in ~/logs-test54-7kCv5UGA confirms SMI3 and
LARB0/2/1 mapped and acquired all clocks. disp_probe_1 began at 0.4265 s.
At 0.4296 s a read at 0x10 faulted in dma_pool_alloc through
cmdq_core_alloc_hw_buffer_clt, cmdqCoreAllocWriteAddress and
cmdqBackupAllocateSlot. PID 1 panicked before Android init. The other
console ends in a shell reboot. Expdb matches the clean signature image.
The earlier vold failure could not be retested.

The GCE device links to an unrecognized mediatek,mailbox-gce supplier.
Driver registration was logged without CMDQ probe or mailbox registration.
The missing probe explains the uninitialized readback pool. Test #55 adds
legacy MT6761 mailbox matching, the GCE_TIMER clock name and seven MT6761
DTS defaults for missing default_tokens. Display waits for the pool before
mapping registers. CMDQ rejects absent devices and avoids null pool calls.
No userdata, encryption or stock DT changes.

Built with KBUILD_BUILD_VERSION=55 and the same 2/32 repack. Confirmed
stock mailbox address, IRQ, clocks, all seven token values, eight EINT
host cases, #55 banner, gzip, both panels, stock ramdisk and DTB. Existing
modpost section mismatch remains. Check for mailbox registration, CMDQ
probe, disp_probe_1 completion, selected panel and Android init on hardware.

- ~/t482l-build/t482l-2gb-test55-boot.img (13,342,720 bytes)
- SHA-256 09410753d9a324c464d66e5dbe28c2e48e76dcbea612f726944099c67408c022

### Test #53 hardware result and #54 display test, 2/32

White screen followed by apparent power-off. console-ramoops-2 confirms #53
and a recovery restart at 8.708 s without panic. The other console ends with
the previous shell reboot. EINT initialized irq=15 at 0.157 s. Android init
reached second stage at 4.582 s. At 7.663 s vold reported -33 and failed
cryptfs enablefilecrypto. Pmsg identifies INVALID_KEY_BLOB. APEX unmount
began at 8.086 s. The encryption error is the leading restart clue. Its
cause is unknown. Preserve userdata and metadata. Compare with a known
working boot on the same ROM. PWM guard fired at 8.691 s without a fault.

Expdb contains LK identifying ili9881_bns080h030hd981d31d_wxga_hsd8.
SMI common and LARB0 failed with -22. M4U and display deferred for SMI,
LCM handle was null and PWM remained unmapped. Check #54 for four SMI
probes, disp_probe_1, panel selection, PWM mapping and the vold result.

#54 adds MT6761 fallback IDs from nr_larbs and cell-index only when
mediatek,smi-id is absent. Count completed clock acquisitions, handle
missing or failed common tables and bound indices. Add legacy camsys and
venc_gcon matches for the LARB2 and LARB1 clock suppliers. No encryption
changes. An initial pre-edit build was set aside after a patch script
error. Rebuilt with KBUILD_BUILD_VERSION=54 and the same 2/32 repack.
Verified changed objects, embedded #54, both panel symbols, gzip, stock
ramdisk and DTB. 20 mocked SMI checks and eight EINT cases passed. One
pre-existing modpost section mismatch remains. See #54 result above.

The initial Android 10 ROM identification was corrected after #56. TWRP backed up
boot and logs to flash-test54-8ntn5ozP, cleared pstore and expdb and
verified the #54 boot write by readback. The #53 kernel console logged
keystore2 and /system/apex/com.android.virt.apex. Verify installed system
and vendor build properties before drawing conclusions about userspace.
The tester later confirmed the earlier 4.9 boot. See #56 for ROM context.

- ~/t482l-build/t482l-2gb-test54-boot.img (13,340,672 bytes)
- SHA-256 c0ac077c66b0b202161f73d794cb34303c03e1ef9faedd785ca0923d2e247615

### TWRP procedure from #53 onward

Before each test, archive pstore, expdb and boot on the PC. Clear pstore
and reset expdb to the empty #51/#52 layout (20 MiB zeroed except for
LOG_EMMC_SIG at the start of the last sector). Flash boot from TWRP and
verify readback before rebooting. Capture both logs on the first return to
recovery. TWRP can generate fresh entries, so check build numbers.

Run tools/testing/t482l/twrp-test.sh on Linux with only the 2/32 device
connected and the image and .sha256 in the current directory. Use bash
twrp-test.sh flash 53 then adb reboot on success. Use bash twrp-test.sh
logs 53 to collect and upload. Replace 53 for later tests. Mock flash and
empty expdb comparison passed. The first hardware flash passed on the 2/32 tablet. TWRP saved the
pre-test backups in flash-test53-7UDKjSaF, cleared both log stores and
verified the #53 boot image by readback. Logs received in ~/logs-test53-E7DGKEqL.

### EINT experiment

- Compared 4.9 `drivers/pinctrl/mediatek/pinctrl-mt6761.c` and
  `pinctrl-mtk-common.c` against 4.19 `mtk-eint.c`. Both describe 160 lines,
  the same interrupt base (0x1000b000), parent SPI 115 and register offsets.
  The 4.9 init loop only writes DOM_EN. The 4.19 loop also masks all 160
  lines with MASK_SET. Tests #48–#50 did not isolate those writes.
- In `drivers/pinctrl/mediatek/mtk-eint.c`, preserve bootloader masks only
  for MT6761 with `mediatek,pctl-regmap` and no `reg_bases`. Keep domain
  creation, IRQ mapping, chained handler and MT6370 probe enabled. The new
  log after hardware init precedes IRQ mapping. Look for the existing
  `eint initialized irq=` after mapping and chained handler registration.
- `irq_create_mapping` takes numeric hwirqs here. It does not translate
  four-cell DT specifiers during that loop. Check consumers separately if
  probes fail. The 4.9 translator also consumed GPIO and mux cells.
- Retain `clk_ignore_unused` from #46 and known-good ramoops parameters
  for the test device. A kernel swap alone will not add those arguments.
  The clock dependency is still unknown.

### Build and testing

- A preliminary build of `9ff289891` with host Clang 14 failed on pointer
  cast warnings in `ccci_hif_dpmaif.c`. Switched to the project's AOSP
  Clang r383902 (11.0.1) without relaxing warnings.
- Reproduce with `KBUILD_BUILD_VERSION=51 tools/testing/t482l/build.sh`
  from the common tree. Defaults use `~/clang-r383902` and an out-of-tree
  `~/t482l-build/common` with ten jobs. Override CLANG_DIR, OUT_DIR or JOBS
  as needed. MACH_MT6761 still selects MTK_DVFSRC in the generated config.
- No local stock boot backups or ADB target at start. No device flashed.

### Results and next boot

- Clean build and script verification passed. Release `4.19.325-astryx-beta+`,
  build #51, Image.gz 12,440,786 bytes, 11 modules. SHA-256
  `9a6f7f7c042732741a79607a8d2f1bdafad61ed8667412c325b4123fe24597a7`.
  Gzip integrity, both LCM symbols and mtk_eint_do_init verified. TEEI v300,
  GSLX68X and AW87519 enabled, binderfs disabled. Existing secure memory
  Kconfig warning, one section mismatch and duplicate MT6359 exports remain.
  `scripts/acer_t482l_vendor_ko_syms.txt` vs Module.symvers still shows CRC
  differences for all nine modules (92 for wmt_drv, 122 for wlan_drv_gen4m).
- `tools/testing/t482l/check-eint.py` passed all eight mock DT combinations
  with the init loop compiled on the host. Driver checkpatch passed.
- `tools/testing/t482l/repack.py BACKUP.img Image.gz NEW.img` uses AOSP
  tools from `~/rom/system/tools/mkbootimg` (override with `--tools DIR`).
  Use an unsigned full v2 backup from the intended tablet. This adds
  clk_ignore_unused if missing, preserves existing ramoops parameters and
  verifies components. Two synthetic 32 MiB backups with different DTBs
  passed with the real kernel, with and without the flag initially present.
  Re-extraction and cmp verified kernel, DTB and ramdisk. Oversize output,
  AVB footer and unknown trailer fixtures were rejected.
- Pending on the #50 tablet first. Preserve a restorable backup and prior
  logs. Check fresh pstore for both EINT messages, MT6370, TEEI_BOOT_OK,
  keymaster, vold and boot completion. Stale pstore is inconclusive. If the
  shutdown persists, isolate domain writes from mapping in a separate build.
- Repeat with the same Image.gz and the other tablet's own boot components.
  Record RAM, LK videolfb panel name, interrupt counts, backlight, touch,
  charging, storage, audio and sleep/wake on each. Neither variant has a
  confirmed #51 boot. The 2/32 repack is covered below.

### 2026-12-30, 2/32 boot image prepared for #51

- Received a 32 MiB backup with kernel 4.9.190+, Android 10 header v2,
  2048-byte pages and the logged ramdisk and DTB hashes. Its MT6761 pinctrl
  node uses mediatek,pctl-regmap without reg_bases, selecting the legacy path.
- The first exact round-trip failed. At offset 12,873,728 the active image
  ends. The partition contains additional data including another DT table at
  26,533,888. AOSP also regenerated the image ID and zeroed the address for
  the unused second stage. Preserve the original address. Only for this
  exact SHA-256 allow a regenerated ID and exclude the unused partition tail.
  Verified the rest of the active stock image byte for byte.
- From the source root run the following with a fresh output filename.

      tools/testing/t482l/repack.py --test51-2gb ~/stock-boot.img ~/t482l-build/test51/Image.gz ~/t482l-build/t482l-2gb-test51-boot.img

- Added clk_ignore_unused and the T482L ramoops arguments recorded in the
  6.5 device BoardConfig and LK reservation notes. The backup itself lacks
  those arguments. Runtime pstore still needs confirmation. Preserved the
  existing permissive SELinux argument and both original buildvariant values.
- Re-extracted and compared kernel, DTB and ramdisk with cmp. Gzip passed.
  Output 13,342,720 bytes, SHA-256
  9c7c1f8084be6645af167a1b6cff2b23dd12b1d7a19794742c81b492633bf38e.
  Original backup unchanged. Generic synthetic repack passed and the 2/32
  mode rejected a different input. No flash or live boot performed. Only use
  this image on the 2/32 test tablet. The 3/32 backup is still needed.

### Test #51 hardware result, 2/32

The tablet powered off again. The tester forced a reboot to TWRP and
pulled console-ramoops and console-ramoops-2 (262132 bytes each) plus a
20971520-byte expdb dump. Both records and the dump arrived. Only
`console-ramoops-2` identified the #51 panic. At 1.046 s MT6370 probe
called Charger_Detect_Release, which passed ERR_PTR(-ENODEV) to
phy_set_mode_ext. Init died and the kernel panicked. The 2/32 stock USB
node has mediatek,usb_sif and lacks phys and dr_mode. Earlier EINT logs
were overwritten. Full EINT operation remains unverified.

### Test #52, 2/32, hardware result received

In drivers/misc/mediatek/usb20/mt6765/usb20.c, check PHY lookup before
publishing glue or allocating MUSB resources. Serialize BC1.2 requests,
keep the latest mode until probe succeeds and clear readiness on removal.
This guards the #51 crash path. USB data and charger detection may still
be unavailable with the legacy DT. Neither variant has a confirmed boot.

    KBUILD_BUILD_VERSION=52 tools/testing/t482l/build.sh
    tools/testing/t482l/repack.py --test51-2gb ~/stock-boot.img ~/t482l-build/common/arch/arm64/boot/Image.gz ~/t482l-build/t482l-2gb-test52-boot.img

Build, gzip, panel symbols, EINT host tests and stock ramdisk and DTB
comparisons passed. The 2/32 image is 13,342,720 bytes with SHA-256
`9d5ffa096e0dbe1f9cb99188b46cf439489c55eea99a22846c5e76deb9b10442`.

### Test #52 hardware result and #53 diagnostic build

The 2/32 console-ramoops-2 identifies #52. At 8.656 s PID 1 init called
reboot. During kernel_restart, device_shutdown called mt65xx_leds_shutdown
and disp_bls_set_backlight(0). disp_pwm_set_backlight_cmdq+0x970 read
0x1c from a zero register base (x21 = 0), causing a panic at 8.692 s.
This is a secondary crash. The initial restart reason is unknown.
The record begins at 8.590 s with 1749 chrdet and 1306 Perf order lines.
The expdb hash matches #51. The pmsg record alone cannot establish which
boot produced the userspace errors. No full boot confirmed on either tablet.

For #53, reject an unmapped PWM base before updating cached brightness or
accessing registers. Rate limit the MT6358 debug print and emit each EAS
readiness warning once. IRQ handling and scheduler decisions are unchanged.
The repeated interrupts and missing display mapping still need diagnosis.

An initial build ran before edits landed. The first patched build failed
on a split warning string. Corrected it and repeated the #52 commands with
build number and output filename changed to 53. Verified embedded #53,
gzip, both panels, eight EINT host cases, stock ramdisk, DTB and repack.
Modpost still reports one section mismatch. See #53 result above.

- ~/t482l-build/t482l-2gb-test53-boot.img (13,342,720 bytes)
- SHA-256 bbc61c34e69358cdb232af4c0b71ed33d82c4104c65ae141bf24e770848b396b
- Capture pstore immediately after one attempt. Look for init errors before
  shutdown, display probe failures and the reboot command.

## Goal

Develop one common Linux 4.19.325 kernel source tree (and ideally a single
boot image) supporting both Acer One 8 T4-82L hardware variants (2/32 GB
and 3 GB). The goal is no longer specific to OxygenOS 16; it is a working
common 4.19 kernel tree for both devices.

Note on environment reset: The previous server workspace (`~/acer-oos16`),
extracted ROM/stock images, toolchains, and build artifacts are no longer
available. Work is restarting from zero locally in
`/run/media/ikaris/Workspace/kernel-4.19`. Technical findings recorded below
from the prior workspace are preserved as reference.

This is the assistant-maintained project log.

## Sources and workspace

- Local workspace: `/run/media/ikaris/Workspace/kernel-4.19` (currently contains only `porting.md`)
- Donor repo: https://github.com/aLpHa-Git-69/kernel_acer_t482l/tree/upstream-4.19.325
- Donor initial commit: 3238d420c981
- Prior development branch (lost with server): `port/acer-common`
- Hardware reference repo: https://github.com/ikaris375/acer-one-8-t482l-kernel-4.9
- Reference kernel: 4.9.190
- Planned local layout (to be recreated):
  - Source trees: `kernels/acer-4.19` and `kernels/acer-4.9`
  - Build outputs: `build/baseline` and `build/ili9881` (or unified config)
  - Local toolchains: `toolchains/` (AOSP Clang + cross-binutils)
  - Device boot/stock dumps (if/when re-acquired): `stock/`

## ROM inspection

- ZIP size: 3,817,994,404 bytes. Archive integrity check passed.
- Port contains boot.img, super.img, three vbmeta images, and flashing scripts.
- Port super is Android sparse, expanded size 5 GiB.
- Logical partitions in metadata slot 0: system_a 3386.06 MiB,
  vendor_a 219.57 MiB, product_a 3.10 MiB. Reported slot B
  entries have zero size.
- Stock super file is approximately 4 GB. Verify exact physical size,
  metadata group limits and image sizes before repacking.
- The port README claims an EROFS-enabled 4.19.325 kernel.
- Port boot command line includes androidboot.selinux=permissive.
  The boot header reports patch level 2099-12. Review the port's
  root and security modifications before hardware testing.
- No flashing scripts were run.

## Boot and DTB inspection

AOSP unpack_bootimg.py extracted the kernel, ramdisk and DTB from
both boot images. Both have header version 2, page size 2048,
kernel load address 0x40080000 and ramdisk load address 0x51b00000.

| Field | Stock | Port |
|---|---:|---:|
| Kernel bytes | 9450531 | 12965087 |
| Ramdisk bytes | 795239 | 14573566 |
| DTB bytes | 92237 | 101651 |

The DTB fields contain Android DT table wrappers. One FDT was
extracted at offset 64 from each and decoded with dtc. Both root
compatible values are mediatek,MT6761. Both table IDs and revisions
are zero. These fields provide no distinction between the variants.

Both FDTs declare memory at 0x40000000 with size 0x20000000
(512 MiB). Runtime memory handling is unverified. Bootloader fixups
or other platform code may affect the final memory map.

Shared reserved-memory requests have matching sizes and allocation
ranges in the inspected DTBs. These include SSPM, SCP, connectivity
and Wi-Fi. Stock also contains zmc-default with compatible
mediatek,zone_movable_cma and soter-shared-mem with compatible
microtrust,shared_mem. Port includes ssmr-reserved-cma_memory with
compatible shared-dma-pool and requested size 256 MiB.
Preserve these differences until bindings and bootloader behavior
are understood.

## Toolchain and builds

- Downloaded AOSP Clang r383902, version 11.0.1.
- Extracted Ubuntu ARM64 and ARM32 cross-binutils into toolchains/cross-binutils.
- Initial build used the host assembler and failed on -EL.
- Added a local clang-tools/as symlink to aarch64-linux-gnu-as and
  used clang -B to select it.
- Added the extracted library directory to LD_LIBRARY_PATH to resolve
  libopcodes-2.38-arm64.so.
- Verified a test object is ELF 64-bit ARM aarch64.
- Build settings use ARCH=arm64, CLANG_TRIPLE=aarch64-linux-gnu-,
  CROSS_COMPILE=aarch64-linux-gnu-, CROSS_COMPILE_ARM32=arm-linux-gnueabihf-,
  LD=ld.lld and LLVM binutils. Builds use out-of-tree O directories.
- Parallel build jobs use nproc, as requested.

### Baseline

- Built acer_t482l_defconfig.
- Image.gz, vmlinux, System.map and Module.symvers were produced.
- 11 modules were produced.
- Warning: accdet_late_init exported twice. Config has
  CONFIG_SND_SOC_MT6357_ACCDET=y and CONFIG_SND_SOC_MT6359_ACCDET=m.
  Review before testing modules on hardware.
- Kconfig reported unmet MTK_SECURE_MEM_SUPPORT dependencies.
  Review before hardware testing.

### ILI9881 variant

- Created port/acer-common branch.
- Copied acer_t482l_ili9881 driver from the 4.9 reference.
- Added conditional registration in mt65xx_lcm_list.c and declaration
  in mt65xx_lcm_list.h.
- Created acer_t482l_ili9881_defconfig. Donor configuration still
  selects JD9365.
- Compilation initially failed because backlight_cust_count and
  backlight_cust fields are absent from the 4.19 LCM_PARAMS API.
- Removed unsupported metadata assignments from the copied driver.
  Backlight-control functions remain in place.
- Build completed. Image.gz is approximately 12 MiB.
- Kernel release: 4.19.325-astryx-beta+.
- acer_t482l_ili9881_lcm_drv was found in vmlinux.
- Generated config selects acer_t482l_ili9881.

## Panel selection

- Donor config selects jd9365_dy080018_iwxim31a_a1_wxga_boe8.
- Reference 4.9 config selects acer_t482l_ili9881.
- Both drivers' compare_id callbacks return 1 unconditionally.
- The MT6761 video Makefile maps to the mt6765 implementation.
- The inspected display code can select a driver by the supplied name.
  The origin and reliability of that name on both tablets remain unverified.
- No safe universal panel detection has been implemented. The current
  builds use separate configurations. Physical panel assignments by RAM
  variant remain unverified.

## Touchscreen investigation

- The 4.9 reference selects gslX680. The 4.19 config selects GSLX68X.
- Both drivers include mediatek,silead_touch matching. The 4.19 driver
  also matches mediatek,cap_touch.
- The 4.9 and 4.19 mtk_gslX680.h files are byte-for-byte identical.
- Relocations in the compiled 4.19 touch object reference GSLX680_FW
  and gsl_config_data_id.
- The 4.19 source also has conditional TP_COMPATIBLE and PTR_FW paths.
- Neither extracted FDT contained the searched silead, cap_touch,
  touchscreen, tpd or gsl strings. Overlays or bootloader changes remain
  possible.
- 4.9 tpd.h defines GTP_RST_PORT=0 and GTP_INT_PORT=1.
- 4.19 tpd.h has conditional GTP_RST_PORT values 2 or 0 and
  GTP_INT_PORT=1. Active branch and physical pin mapping remain unknown.
- Both mtk_tpd.c files use named pinctrl states including
  state_eint_as_int, state_eint_output0/1 and state_rst_output0/1.
- Do not change selectors until their mapping is understood.
- No touch changes or hardware tests have been performed.

## Current checkpoint

- Baseline and ILI9881 kernel builds produced artifacts.
- Touch firmware matches the reference header.
- Touch initialization, I2C, pinctrl and interrupt behavior remain unverified.
- DTB adaptation, panel selection, vendor compatibility and boot packaging
  remain pending.
- Stock super capacity and a safe repack remain pending.
- No hardware boot test has been performed.

## Next steps

1. Determine active touch selector branches and pinctrl mapping.
2. Compare relevant stock and donor DT bindings and initialization.
3. Adapt only the driver or DT settings shown to need changes.
4. Establish reliable panel selection or retain variant-specific builds.
5. Review memory reservations, vendor interfaces and kernel configuration warnings.
6. Build and inspect both configurations.
7. Prepare a recovery path and a controlled boot test when hardware is available.
8. Repack super for the verified physical capacity and group limits.
9. Test both variants when available and record results.

## Change log

### Initial documentation checkpoint

Recorded the ROM inspection, boot and DTB analysis, toolchain setup,
baseline build, ILI9881 integration and build fix, and touchscreen
investigation from the conversation. No physical tablet test has
been reported.

### Log policy

Update this file after each meaningful change, build, failure or test.
Record exact commands, changed paths, results and unresolved issues when
available. Keep credentials and device-specific identity data out of the log.

### Touch pin mapping follow-up

- The latest source inspection confirmed GTP_RST_PORT=0 in the 4.9
  tpd.h and conditional values 2 or 0 in 4.19. Both define GTP_INT_PORT=1.
- The header searches inside the GSL driver directories had no matches.
  The definitions live in the shared tpd.h.
- Both mtk_tpd.c files look up named pinctrl states, including reset
  and interrupt output states. No physical GPIO assignment is established
  by the selector constants alone.
- No touch source changes have been made. Next inspect the conditional
  definitions and the selector-to-state functions in both trees.

### Touch selector condition resolved in source

- In 4.19 tpd.h, GTP_RST_PORT=2 only when
  CONFIG_TOUCHSCREEN_HIMAX_CHIPSET_8789P1_8185P3 is defined.
  Otherwise GTP_RST_PORT=0. GTP_INT_PORT=1 in both branches.
- The 4.9 tpd.h sets reset=0 and interrupt=1.
- Check the generated ILI9881 .config to determine the active 4.19
  branch. Compare pinctrl state selection and board pinctrl data next.
- No source changes or hardware tests were reported in this step.

### Touch selector checkpoint

- In build/ili9881/.config, CONFIG_TOUCHSCREEN_MTK_GSLX68X=y and
  CONFIG_TOUCHSCREEN_HIMAX_CHIPSET_8789P1_8185P3 is not set.
- The active 4.19 header therefore selects reset=0 and interrupt=1,
  matching the 4.9 header. These are logical selectors.
- The inspected pinctrl implementation selects named reset and
  interrupt states. Board pinctrl data and runtime behavior remain
  unverified. No touch patch is justified by the selector values alone.
- Next: build and inspect source DTBs offline before boot packaging.

### DTB build attempt

- Ran the ILI9881 out-of-tree build with the dtbs target.
- It failed with exit code 2 on unrelated auto2712p1v1-ivi DTBs.
  dtc reported duplicate labels in mt2712.dtsi, including imgsys, bdpsys and vdecsys.
- Do not force invalid DTBs or modify unrelated MT2712 sources.
- Next build the relevant MT8766 board DTB target after checking the
  configured DTB name and Makefile. No boot image has been packaged.

### Targeted MT8766 DTB build attempt

- The individual mediatek/tb8766p1_64_bsp.dtb build failed.
- The preprocessor could not find tb8766p1_64_bsp/cust.dtsi,
  included at line 540 of tb8766p1_64_bsp.dts.
- Determine whether the include exists elsewhere, requires a build
  include path, or is absent from the donor checkout.
- This candidate has not been established as the Acer's correct DTB.
  Keep the extracted original boot DTBs unchanged.

### Missing board include and sorted DT comparison
- find reported no tb8766p1_64_bsp/cust.dtsi in the checkout. The displayed
  matching project paths are camera sources. No cust.dtsi was displayed by
  the tracked-file search. Check all cust.dtsi locations without truncation
  and inspect build rules for generated or externally supplied includes.
- Sorted decompilation of the stock and donor FDTs succeeded. The diff
  contains 4475 lines. Early differences include aliases and phandles,
  so line count alone does not measure hardware incompatibility.
- Next inspect DTS build rules, include directories and the original boot
  build workflow. Preserve both extracted FDTs as references. Compare
  meaningful nodes and properties after identifying the board source.

### Board DTS source inventory
- The tracked 4.19 tree contains references to tb8766p1_64_bsp/cust.dtsi
  in multiple DTS files but no tracked cust.dtsi was reported. The 4.9
  tree has arch/arm64/boot/dts/include/akita_row_call/cust.dtsi, a
  differently named project. Do not substitute it without board evidence.
- scripts/Makefile.lib uses scripts/dtc/include-prefixes for includes.
- Donor .github/workflows/build.yml builds Image.gz and modules and copies
  Image.gz into an AnyKernel3 directory. No explicit DTB or boot.img build
  appeared in the workflow search. This does not establish which DTB
  AnyKernel3 preserves or replaces.
- Next inspect the generated config, Image.gz contents, AnyKernel3
  packaging scripts and include-prefixes. No device test has occurred.

### Donor packaging workflow
- Workflow lines 172 onward clone AnyKernel3, copy the project's
  anykernel/anykernel.sh and built Image.gz, and create a ZIP.
- The workflow also checks Module.symvers against
  scripts/acer_t482l_vendor_ko_syms.txt. The pasted output was truncated,
  so the outcome of the check is unknown.
- file identifies the local built Image.gz and extracted donor boot kernel
  as gzip. This does not establish whether either has an appended DTB.
- Next inspect anykernel/anykernel.sh and scan the gzip payloads and
  trailing bytes for FDT magic. Keep the two boot images unchanged.

### Kernel gzip and DTB placement
- Donor anykernel/anykernel.sh reads the boot partition, unpacks it with
  magiskboot, replaces the kernel with Image.gz, then repacks the original
  boot image. Exact handling of other fields depends on magiskboot.
- Our Image.gz and the ROM boot kernel have complete gzip streams with
  no trailing bytes or FDT magic reported. The stock boot kernel has
  92,173 trailing bytes, starting with FDT magic at offset zero.
- The unpacked boot images also reported separate header-v2 DTB sections
  (stock 92,237 bytes, ROM 101,651 bytes), containing Android DT tables.
  Verify whether the stock trailing FDT equals the table entry. The
  bootloader's required placement remains unknown.
- No matching DTB/DTBO/APPENDED/IMG_GZ configuration lines were printed.
  No boot image has been modified or tested.

### Stock FDT identity verified
- The 92,173 bytes after the stock kernel gzip stream exactly equal the
  extracted boot-header DT table entry. Both SHA256 values are
  e56cf5abd82092739012df22bb3b48c363d5f64d2e5c4180fe30dda40c70d6ed.
- This proves duplication in this stock image only. It does not prove
  whether the bootloader uses the appended FDT, the header table, or both.
- Next inspect board-specific nodes and pinctrl bindings in both reference
  FDTs against the 4.19 driver expectations. No boot image changes or
  hardware testing have been performed.

### Panel binding search
- Neither decompiled reference FDT matched elink,lcm, pwr18-gpios,
  pwr33-gpios, rst-gpios, stby-gpios, silead_touch, cap_touch,
  state_rst_output, state_eint_as_int, ili9881 or jd9365 in the search.
- The copied 4.9 panel driver previously showed an of_find_compatible_node
  lookup for elink,lcm. Inspect its actual GPIO initialization and power
  callbacks, including fallback paths, before concluding whether it can work.
- The previous sed range displayed the initialization command table and
  did not establish GPIO behavior. No hardware test has occurred.

### Correction: copied panel GPIO implementation
- The current 4.19 copied ILI9881 source grep returned only
  #include "disp_dts_gpio.h"; no lcm_init_gpios function was found.
- The earlier assumption that this copied driver uses elink,lcm was
  unsupported. Inspect the actual init/suspend/resume callbacks and
  compare the copied source with its 4.9 original.
- Absence of the searched DT properties alone does not establish a
  panel failure. No source changes or hardware testing in this step.

### Panel callback comparison
- The diff between the 4.9 and copied 4.19 ILI9881 C files shows only
  removal of five unsupported backlight_cust fields in LCM_PARAMS.
- The init callback toggles lcm_util.set_reset_pin(0/1/0/1) with delays,
  then sends the panel init table. Registration includes init_power,
  suspend_power and resume_power callbacks.
- Next inspect those three callback bodies and the 4.19 display framework
  implementation of set_reset_pin. Determine how reset and power reach
  board hardware. No runtime confirmation is available.

### Panel power and reset call sites
- The copied ILI9881 t482l_init_power() calls display_bias_enable()
  and logs a warning on error.
- In video/mt6765/dispsys/ddp_dsi.c, lcm_set_reset_pin is assigned
  to utils->set_reset_pin. Its body and the bias helper implementation
  still need inspection. The prior grep did not show the full power
  callback bodies.
- Next trace both paths and any required pinctrl/regulator resources.
  No hardware test has occurred.

### Reset and bias implementation traced
- Panel init_power calls display_bias_enable(), suspend_power calls
  display_bias_disable(), and resume_power calls init_power.
- mt6765/dispsys/ddp_dsi.c lcm_set_reset_pin() writes the MMSYS LCM
  reset register in one branch and selects DTS_GPIO_STATE_LCM_RST_OUT1
  or OUT0 in the other, depending on _is_lcm_cmd_mode().
- lcm/lcm_pmic.c contains two definitions of display_bias_enable();
  inspect surrounding preprocessor guards and generated config to identify
  the active implementation. The linked-symbol command did not complete
  (shell displayed a continuation prompt). No hardware test performed.

### Bias helper linked
- Panel power callbacks call display_bias_enable/disable.
- lcm_pmic.c has conditional implementations, including no-op functions
  returning zero. The pasted source omitted the preprocessor guards.
- nm confirms both helpers and lcm_set_reset_pin are linked in the
  ILI9881 vmlinux. Symbol presence does not prove regulator operations.
- Next disassemble the linked helpers and inspect the source guards to
  determine whether the real regulator path is active.

### Final checkpoint before pause

- The guard for the real lcm_pmic.c regulator implementation is
  CONFIG_RT5081_PMU_DSV or CONFIG_MT6370_PMU_DSV. The alternative
  implementation returns zero without enabling or disabling regulators.
  The user's pasted output does not establish which flags are enabled.
- llvm-objdump 11 rejected --disassemble-symbols. This is a host tool
  option issue, not a kernel build failure. Linked helper symbols exist.
- In this build, nm reported display_bias_enable at ffffff800885612c
  and display_bias_disable at ffffff800885615c. Inspect the address
  range or generated config when work resumes. Addresses change on rebuild.
- No source changes, boot packaging, flashing or hardware tests were
  performed during the latest inspection.

## Current status & roadmap (local restart)

All previous server files, builds, toolchains, and extracted images are gone;
the local workspace starts clean with only `porting.md`. The goal is now a
common 4.19.325 kernel tree working across both Acer One 8 T4-82L variants
(not tied to OxygenOS 16).

### New roadmap

1. **Workspace & toolchain setup (local)**
   - Clone `kernel_acer_t482l` (`upstream-4.19.325`) into `kernels/acer-4.19`
     and `acer-one-8-t482l-kernel-4.9` into `kernels/acer-4.9`.
   - Create a fresh `port/acer-common` branch in `kernels/acer-4.19`.
   - Set up AOSP Clang (r383902 / 11.0.1 or compatible) and ARM64/ARM32
     cross-binutils locally in `toolchains/` (with the `clang-tools/as`
     symlink and `LD_LIBRARY_PATH` fix if needed, or verify host binutils).

2. **Baseline build & config audit**
   - Build `acer_t482l_defconfig` out-of-tree (`build/baseline`) to verify
     the local toolchain.
   - Check the previously observed config issues:
     - `CONFIG_RT5081_PMU_DSV` / `CONFIG_MT6370_PMU_DSV` (determines whether
       `lcm_pmic.c` `display_bias_enable`/`disable` are real or no-op stubs).
     - `accdet_late_init` duplicate export (`CONFIG_SND_SOC_MT6357_ACCDET=y`
       and `CONFIG_SND_SOC_MT6359_ACCDET=m`).
     - Unmet `MTK_SECURE_MEM_SUPPORT` Kconfig dependencies.
   - Inspect `scripts/acer_t482l_vendor_ko_syms.txt` and `anykernel/anykernel.sh`
     in the donor repo to see vendor module symbol requirements.

3. **Panel (ILI9881 + JD9365) & dual-variant support**
   - Re-port `acer_t482l_ili9881` from `kernels/acer-4.9` into `port/acer-common`
     (registering in `mt65xx_lcm_list.c`/`.h` and removing the 5 unsupported
     `backlight_cust` fields in `LCM_PARAMS`).
   - Verify panel power (`display_bias_enable`/`disable`), reset pinctrl
     (`lcm_set_reset_pin` / `DTS_GPIO_STATE_LCM_RST_OUT*`), and how the
     bootloader supplies the LCM name on both variants.
   - Investigate whether both panel drivers (`jd9365_dy080018_iwxim31a_a1_wxga_boe8`
     and `acer_t482l_ili9881`) can coexist in a single defconfig/Image.gz
     (driven by bootloader-passed `lcm=` name or proper `compare_id`), or if
     variant-specific defconfigs on the common tree are safer.

4. **Touchscreen & board hardware parity (4.9 vs 4.19)**
   - Compare `gslX680` / `GSLX68X` driver paths, `mtk_tpd.c` pinctrl states,
     I2C bus/address, and interrupt/reset wiring between 4.9 and 4.19.
   - Check other board-specific peripherals in 4.9 vs 4.19 (audio, sensors,
     camera, battery/charger, Wi-Fi/BT, memory/CMA).

5. **DTB & boot image compatibility**
   - Investigate how the donor tree handles DTBs (given the missing
     `tb8766p1_64_bsp/cust.dtsi` and `anykernel.sh` kernel-only replacement
     pattern) and whether stock/target boot DTBs can be reused as-is.
   - When a stock `boot.img` (or recovery dump) and hardware are available,
     verify DTB, memory reservations, and `Module.symvers` compatibility.

6. **Controlled hardware testing**
   - Prepare a recoverable boot test (`fastboot boot` or backup-first flash)
     and validate boot, display, touch, and core peripherals on both variants.

## Change log

### 2026-12-30 — Fixed pinctrl, mt6397 MFD, mt6357 regulators & msdc DT (#27–#30)

- **Test #27** (`build/common/pstore-test27/expdb-test27.bin`, build `#26`):
  - Root cause of `1000b000.pinctrl` not binding: stock 4.9 DTB uses
    `mediatek,pctl-regmap` (same 8 `syscfg_pctl_*` nodes) instead of `reg_bases`,
    has no separate `eint` node (`pinctrl@1000b000` holds the EINT `reg`/IRQ),
    and `msdc0` pinctrl subnodes lack `pinmux` properties.
  - Added DT fallbacks in `drivers/pinctrl/mediatek/pinctrl-paris.c` and
    `drivers/pinctrl/mediatek/pinctrl-mtk-common-v2.c`.
  - `expdb-test27.bin` confirmed `1000b000.pinctrl` and `mt6357-regulator` probed,
    then `mt6397_probe` panicked at `0x88` (`irq_domain_remove(NULL)` after
    `devm_mfd_add_devices` returned `-EEXIST` trying to add `"mt-pmic"` debug
    cell on top of the root `"mt-pmic"` platform device).
- **Test #28** (`build/common/pstore-test28/`):
  - Filtered out the `"mt-pmic"` debug cell when parent is `"mt-pmic"` and
    guarded `if (pmic->irq_domain) irq_domain_remove(pmic->irq_domain);` in
    `drivers/mfd/mt6397-core.c`.
  - `mt6397_probe` succeeded without panic, and tablet powered off ~30s later.
- **Test #29** (`build/common/pstore-test29/expdb-test29.bin`, build `#28`):
  - Added temporary `panic("kernel_power_off trap")` in `kernel/reboot.c`
    (subsequently reverted).
  - `expdb-test29.bin` showed `#28` reached `init first stage started!` without
    hitting `kernel_power_off()`, and revealed two remaining blockers:
    1. `11230000.msdc` (eMMC) returned `-ENODEV` because `mt6357-regulator.c`
       had set `config.of_node` to `ldo_regulators` instead of the child node
       (`ldo_vemc`), so `vmmc-supply` never matched.
    2. `11240000.msdc` (SD) returned `-ENODEV` due to missing
       `mediatek,pwrap-regmap` in 4.9 DTB.
    3. Stock 4.9 DTB regulators lack `regulator-always-on` / `regulator-boot-on`,
       causing `regulator_init_complete()` at 30s to disable core PMIC rails
       (explaining the corners-darkening display and power-off).
- **Test #30**:
  - Fixed `drivers/regulator/mt6357-regulator.c` to look up the child regulator
    node under `buck_regulators` / `ldo_regulators` and mark non-peripheral
    MT6357 rails `always_on` when parent is `mediatek,mt_pmic`.
  - Added `"mediatek,pwrap"` fallback for `msdc1` in
    `drivers/mmc/host/mediatek/ComboA/mt6765/msdc_cust.c`.
  - Rebuilt `Image.gz` (`-j10`), repacked `build/common/stock-4.19-boot.img`,
    flashed, and rebooted.

### 2026-12-30 — eMMC, binderfs, TEEI v300 unblocked (`TEEI_BOOT_OK`), and EINT isolation (#31–#50)

- **Tests #31–#37 (`pstore-test31`..`pstore-test37`):**
  - Added `"mediatek,iocfg_0"` / `"mediatek,iocfg_2"` / `"mediatek,topckgen"` /
    `"mediatek,infracfg_ao"` fallbacks and `IS_ERR_OR_NULL` guards in
    `drivers/mmc/host/mediatek/ComboA/mt6765/msdc_cust.c`; `mmcblk0` probed
    cleanly and Android `init` mounted `super` (`system`, `vendor`, `product`),
    `md_udc`, `nvcfg`, `persist`, loaded SELinux policy, and reached
    `post-fs-data` + `vold`.
  - Disabled `CONFIG_ANDROID_BINDERFS` in `drivers/misc/mediatek/Kconfig.default`
    and `arch/arm64/configs/acer_t482l_defconfig` (fixing `init` SIGSEGV in
    `InitBinder`).
  - Ported `teei/300` from `kernels/acer-4.9/drivers/misc/mediatek/teei/300`
    into `kernels/acer-4.19/drivers/tee/teei/300` with
    `CONFIG_MICROTRUST_TEE_VERSION="300"`. `teei_daemon` reached
    `TEEI WorkQueue Created` -> `TEEI VFS Buffer Created`, then stalled in
    `boot_stage1()`.
  - Added `gpiochip_add_pin_range()` fallback in
    `drivers/pinctrl/mediatek/pinctrl-paris.c` when `"gpio-ranges"` is absent;
    `1000b000.pinctrl` probed and `mt6370_pmu` passed `gpio_request_one()`,
    failing at `gpio_to_irq()` (`mt6370_pmu_irq_register: irq mapping fail`).
- **Tests #38–#41 (`pstore-test38`..`pstore-test41`):**
  - **Test #38 (`expdb-test38.bin`):** `mtk_build_eint` failed on
    `1000b000.pinctrl` and left `hw->eint` non-NULL with `hw->eint->hw == NULL`,
    causing a NULL dereference panic in `mtk_eint_set_debounce+0x38` (from
    `msdc_of_parse`).
  - **Test #39 (`#40`):** Updated `mtk_build_eint()` in
    `drivers/pinctrl/mediatek/pinctrl-mtk-common-v2.c` to log exact failure
    reasons and `devm_kfree` / `hw->eint = NULL` on error. Panic resolved;
    `mt6370_pmu` failed cleanly with `-524` (`-ENOTSUPP`).
  - **Test #40 (`#41`, `pstore-test40/console-ramoops-2`):** Removed
    `initcall_debug` from cmdline so early boot remained in pstore. Observed
    `mt6761-pinctrl 1000b000.pinctrl: eint of_iomap returned NULL` and
    `[TEEI] secondary_boot_stage1 enter vfs=bae00000 tlog=bcb80000` hanging
    inside `teei_secure_call(N_INIT_T_BOOT_STAGE1, ...)` on CPU 0.
  - **Test #41 (`#42`):** Added `platform_get_resource(pdev, IORESOURCE_MEM, 0)`
    + `ioremap` fallback in `mtk_build_eint()`. Device cold-powered-off without
    updating `console-ramoops-2` or `expdb`.
- **Tests #42–#47 (`pstore-test42`..`pstore-test47`) — TEEI v300 fully unblocked:**
  - **Test #43 (`#44`):** Reserved `teei_low_mem_pa` (2 MB in
    `0x40000000..0x80000000`) in `arch/arm64/mm/init.c` for `tz_log` and
    `boot_vfs_addr` (`vfs=7ed50000 tlog=7ec50000`).
  - **Test #45 (`#46`):** Temporarily bypassed `mtk_build_eint` to restore
    pstore preservation; `console-ramoops-2` updated cleanly and showed
    `vfs=7ed50000 tlog=7ec50000` still hanging in `N_INIT_T_BOOT_STAGE1`.
  - **Test #46 (`pstore-test46/console-ramoops-2`):** Added `clk_ignore_unused`
    to boot cmdline. `N_INIT_T_BOOT_STAGE1` returned `SMC_CALL_DONE` (`69`),
    reaching `TEEI BOOT Stage1 Completed`, `TEEI BOOT Stage2 Completed`, and
    `TEEI BOOT Service1 Inited`, before hitting `capi reserve memory is NULL!
    (TEEI_BOOT_ERROR_INIT_CAPI_FAILED)`.
  - **Test #47 (`pstore-test47/console-ramoops-2`):** Added `soter_capi_pa`
    (2 MB `no-map` in `0x40000000..0x90000000`) in `arch/arm64/mm/init.c` and
    fallback in `drivers/tee/teei/300/tee/soter/core.c`. TEEI completed
    `TEEI NEW CAPI Inited`, `TEEI BOOT Keymaster Unlocked`,
    `TEEI BOOT Decrypt Unlocked`, `TEEI BOOT Load TEES Completed`,
    `TEEI_BOOT_OK`, and `[vendor.soter.teei.init]=[INIT_OK]`.
- **Tests #48–#50 (`pstore-test48`..`pstore-test50`) — EINT cold power-off isolation:**
  - **Test #48 (`#48`):** Re-enabled `mtk_build_eint` alongside `TEEI_BOOT_OK`;
    device cold-powered-off without updating `console-ramoops-2`.
  - **Test #49 (`#49`):** Kept `mtk_build_eint` enabled and temporarily bypassed
    `mt6370_pmu_probe()`; still cold-powered-off (`console-ramoops-2` unchanged).
  - **Test #50 (`#50`):** Kept `mt6370_pmu_probe()` bypassed and commented out
    `irq_set_chained_handler_and_data()` in `mtk_eint_do_init()`; still
    cold-powered-off (`console-ramoops-2` unchanged).
  - **Current state:** All temporary diagnostic bypasses (`mt6370_pmu_probe`,
    `mtk-eint.c` chained IRQ comment-out, `mt_power_off` restart, and
    `boot_stage1` `pr_info`) were reverted in the working tree. Remaining
    open issue: initializing `mtk_build_eint` / `mtk_eint_do_init` on
    `1000b000.pinctrl` causes a cold power-off (before `mt6370_pmu` or the
    chained GIC handler runs), whereas bypassing `mtk_build_eint` leaves
    `mt6370_pmu` (`5-0034`) unprobed (`-524`), causing the LCD bias
    darkening/flickering and `keymaster` / `vold` stall.
  - **Next:** Investigate why `mtk_eint_do_init` (`mtk_eint_hw_init` writing
    `dom_en`/`mask_set` at `0x1000b000` or `irq_create_mapping` on
    `pinctrl@1000b000` with `#interrupt-cells = <4>`) triggers a hardware/PMIC
    cold power-off, and identify which clock `clk_ignore_unused` kept alive
    for `N_INIT_T_BOOT_STAGE1`.

### 2026-12-30 — Pinpointed mt-pmic deferral to 1000b000.pinctrl (#24–#26)

- **Test #24** (`build/common/pstore-test24/console-ramoops-test24.txt`):
  - Rebuilt `Image.gz` (`exit 0`, 16s) with the `pwrap`/`mt6397`/`mt6357` edits
    and repacked `build/common/stock-4.19-boot.img` (`13,400,064` B).
  - `1000d000.pwrap` probed cleanly (`returned 1` = bound).
  - `mt-pmic` still returned `-517` (`-EPROBE_DEFER`) in `0–1 us` before
    `mt6397_probe` ever ran, keeping `ldo_vemc` and `11230000.msdc` deferred.
- **Test #25** (`build/common/pstore-test25/`):
  - Repacked `stock-4.19-boot.img` with `of_devlink=0` in `--cmdline`; tablet
    turned off and `pstore` was not overwritten (remained identical to `#24`).
- **Test #26** (`build/common/pstore-test26/console-ramoops-test26.txt`):
  - Added temporary `dev_info` diagnostics in `drivers/base/core.c`
    (`device_links_check_suppliers`) and `drivers/mfd/mt6397-core.c`
    (`mt6397_probe`), rebuilt without `of_devlink=0`, and booted.
  - Log confirmed exact blocker:
    `platform mt-pmic: deferred: supplier 1000b000.pinctrl status=0`.
  - `1000b000.pinctrl` is not bound (`DL_STATE_DORMANT`), blocking `mt-pmic`,
    `mt6357-regulator`, `ldo_vemc`, and `11230000.msdc` (eMMC).
- Reverted the temporary diagnostic `dev_info` edits in `drivers/base/core.c`
  and `drivers/mfd/mt6397-core.c`.
- **Next:** Inspect `pinctrl@1000b000` in the stock 4.9 DTB vs `4.19` MT6761
  pinctrl driver (`drivers/pinctrl/mediatek/pinctrl-mt6761.c` /
  `pinctrl-mtk-common*.c`) to see why `1000b000.pinctrl` did not probe.

### 2026-12-30 — Reached Android init; fixing pwrap/mt6357/msdc0 DT binding (#23)

- `console-ramoops-test23.txt` (`#23`) confirmed `gpufreq`, `pvr`, `dispsys`,
  and `mtkfb@0` all probed cleanly, and the kernel finished `kernel_init`
  (`BOOTPROF: 3803.006393:Kernel_init_done`) and launched `/init` (`init first stage started!`)!
- `init` stalled waiting for `boot, md_udc, recovery, super, vbmeta_system, vbmeta_vendor`
  because `11230000.msdc` (eMMC) deferred (`-517`) on `vmmc-supply` (`ldo_vemc`).
- Root cause: stock 4.9 DTB defines `pwrap@1000d000` (`compatible = "mediatek,pwrap"`,
  no `reg-names`/`resets`/`clocks`/child) and a sibling `mt-pmic` node
  (`compatible = "mediatek,mt_pmic"` with `buck_regulators` / `ldo_regulators`
  and no `interrupts`), so `mtk-pmic-wrap` and `mt6397-core` (`mt6357`) never probed.
- Fix:
  - Added `"mediatek,pwrap"` & `"mediatek,mt_pmic"` compatibility and optional
    reset/clk/mem-resource handling to `drivers/soc/mediatek/mtk-pmic-wrap.c`.
  - Added `"mediatek,mt_pmic"`, `pwrap_node_to_regmap` fallback, and optional
    IRQ handling to `drivers/mfd/mt6397-core.c`.
  - Mapped `buck_regulators` / `ldo_regulators` child nodes in
    `drivers/regulator/mt6357-regulator.c` so `ldo_vemc` registers for `msdc0`.
- Rebuilding `Image.gz` (`-j10`), flashing, and rebooting to test.

### 2026-12-30 — Fixed gpufreq VCORE optional & APMIXED DT fallback (#22)

- `console-ramoops-test22.txt` (`#22`) showed `gpufreq` got past
  `efuse_segment_cell` and then aborted probe with `cannot get VCORE`
  (stock 4.9 DTB `gpufreq` node has no `vcore-supply`, so
  `devm_regulator_get_optional` returns `-ENODEV`), leaving `g_pmic != NULL`
  while `g_apmixed_base` and `g_power_table` were uninitialized, causing
  `__mt_gpufreq_kick_pbm+0x2c` to fault at `0.776s`.
- Fix in `drivers/gpu/mediatek/gpufreq/mt6761/mtk_gpufreq_core.c`:
  - Treat missing `reg_vcore` (`!= -EPROBE_DEFER`) as `NULL` and guard
    `regulator_set_voltage`/`regulator_get_voltage` calls; free/null `g_pmic`
    on `-EPROBE_DEFER`.
  - Add `"mediatek,apmixed"` DT fallback for `g_apmixed_base`.
- Rebuilding `Image.gz` (`-j10`), flashing, and rebooting to test.

### 2026-12-30 — Fixed gpufreq efuse_segment_cell fallback at 0.792s (#21)

- `console-ramoops-test21.txt` (`#21`) confirmed the clock compatible fixes
  worked: `gpufreq` got all its clocks (`clk_mux`, `clk_main_parent`,
  `mtcmos_mfg*`) and boot reached `0.792s` (`pvr_init` -> `MTKEnableMfgClock`).
- However, `__mt_gpufreq_pdrv_probe` failed with `-2` (`-ENOENT`) at `0.426s`
  because stock 4.9 DTB lacks `efuse_segment_cell`, leaving `g_pmic` NULL and
  causing `clk_core_enable` in `mt_gpufreq_enable_MTCMOS` to fault (`0xffffffffffffffff`)
  at `0.792s`.
- Fix: fallback to `g_efuse_id = 0` when `efuse_segment_cell` is missing in
  `__mt_gpufreq_pdrv_probe()` (`drivers/gpu/mediatek/gpufreq/mt6761/mtk_gpufreq_core.c`).
- Rebuilding `Image.gz` (`-j10`), flashing, and rebooting to test.

### 2026-12-30 — Fixed clock driver DT compatibles & bypassed eem_init (#20)

- Booting `stock-boot.img` to Stock ROM cleared the stuck LK/PMIC state and
  confirmed `fastboot boot` does not work on this MediaTek LK (must always
  flash `/dev/block/by-name/boot`).
- Bypassed `eem_init()` in `drivers/misc/mediatek/base/power/eem_v2/mt6761/mtk_eem.c`
  (`#20`), advancing boot to `0.500555s` where `hotplug_cb_init` ->
  `mp_enter_suspend(0, 1)` faulted on `PLLON_CON0` (`apmixed_base + 0x44` =
  `NULL + 0x44`).
- Root cause: 4.19 MT6761 clock drivers only matched `mediatek,mt6761-*`
  compatibles, whereas the stock 4.9 DTB uses unprefixed compatibles
  (`mediatek,apmixed`, `mediatek,topckgen`, `mediatek,infracfg_ao`,
  `mediatek,scpsys`, `mediatek,mmsys_config`). That also caused `dispsys`,
  `smi`, `gce`, `i2c`, `msdc`, and `usb0` to defer (`-517`).
- Fix: added the 4.9 DTB compatibles to `clk-mt6761.c`, `clk-mt6761-pg.c`,
  and `clk-mt6761-mm.c`.
- Rebuilding `Image.gz` (`-j10`), flashing, and rebooting to test.

### 2026-12-30 — Fixed eem_init01() infinite loops hanging PID 1 at 0.498s

- `console-ramoops-test15.txt` (`#15`) confirmed the `sspm_mbox_read` panic at
  `5.473s` is fixed (no kernel panic in log), and revealed PID 1 (`swapper/0`)
  hung inside `eem_init` after `mt-eem 1100b000.eem_fsm: Linked as a consumer to regulator.0`
  (`0.498768s`), never printing `initcall eem_init returned`.
- Root cause: `eem_init01()` (`drivers/misc/mediatek/base/power/eem_v2/mt6761/mtk_eem.c`)
  has two unbounded `while` loops (`while (det->real_vboot != det->VBOOT)` and
  `while (1)` waiting for `out == final_init01_flag`). When `get_devinfo` /
  `vproc` / `init01` does not match on the stock 4.9 DTB, CPU 0 spins forever
  until the hardware watchdog resets/powers off the tablet.
- Fix: bounded both loops in `eem_init01()` (`timeout > 3000` for `vboot`,
  `timeout > 1000` for `init01` bankmask) with error logs.
- Rebuilding `Image.gz` (`-j10`), flashing, and rebooting to test.

### 2026-12-30 — Fixed sspm_mbox NULL base dereference at 5.473s

- `console-ramoops-test14.txt` (`#14`) showed `mt-cpufreq` and `eem` probed
  cleanly, and the kernel booted to `5.473s` before panicking in
  `memcpy_from_sspm+0x40/0x5c` (`lr: sspm_mbox_read+0x50/0x64`), called by
  `mcdi_get_cluster_off_cnt` -> `mcdi_heart_beat_log_dump` -> `menu_reflect`.
- Root cause: `sspmmbox[mbox].base` (and/or `in_out`) is `NULL` on the stock
  4.9 DTB, and `sspm_mbox.c` did not check `desc->base` or `desc->in_out`.
- Fix: added NULL guards for `desc->base` and `desc->in_out` in
  `sspm_mbox_addr()`, `sspm_mbox_read()`, `sspm_mbox_write()`,
  `sspm_mbox_polling()`, and `sspm_mbox_send()`
  (`drivers/misc/mediatek/sspm/sspm_mbox.c`).
- Rebuilding `Image.gz` (`-j10`), flashing, and rebooting to test.

### 2026-12-30 — Fixed cpufreq APMIXED DT fallback at 0.493s

- `console-ramoops-test13.txt` (`#13`) showed `mt_cpufreq_dts_map()` failed
  looking up `"mediatek,mt6761-apmixedsys"` (`APMIXED Not Found`), leaving
  `apmixed_base = 0` so `get_cur_phy_freq()` faulted reading `0x1000c310`.
- Stock 4.9 DTB (`fdt.dts`) uses `compatible = "mediatek,apmixed", "syscon";`.
- Added fallback `of_find_compatible_node(NULL, NULL, "mediatek,apmixed")`
  in `mt_cpufreq_dts_map()` (`mtk_cpufreq_platform.c`) so both 4.19 and 4.9
  DTBs work.
- Rebuilding `Image.gz` (`-j10`), flashing, and rebooting to test.

### 2026-12-30 — Fixed gpufreq/pvr NULL dereference at 0.484s

- `console-ramoops-test12.txt` (`#12`) showed `gpufreq` deferred (`-517`) in
  `device_initcall`, and `pvr_init` (`late_initcall`) ran before
  `deferred_probe_initcall`, calling `MTKRGXDeviceInit()` ->
  `mt_gpufreq_voltage_enable_set()` -> `mtk_pm_qos_update_request(&g_pmic->mtk_pm_vgpu, ...)`
  with `g_pmic == NULL` (`0x50` NULL deref panic at `0.484242s`).
- Fix:
  - Added `if (!g_pmic)` guard returning `-EPROBE_DEFER` in
    `mt_gpufreq_voltage_enable_set()` (`drivers/gpu/mediatek/gpufreq/mt6761/mtk_gpufreq_core.c`).
  - Moved `pvr_init` from `late_initcall` to `late_initcall_sync`
    (`drivers/gpu/mediatek/gpu_rgx/m1.15ED6070602/services/server/env/linux/pvr_platform_drv.c`).
- Rebuilding `Image.gz` (`-j10`), flashing, and rebooting to test.

### 2026-12-30 — Fixed scp_pll_ctrl_set NULL deref & moved scp_init to late_initcall_sync

- `console-ramoops-test11.txt` (`#11`) showed `scp_dvfs` returned `-517`
  (`-EPROBE_DEFER`) in `device_initcall_sync(scp_init)`, so `mt_scp_pll` was
  NULL when `scp_init` called `scp_pll_ctrl_set(1, 26)` -> NULL pointer
  dereference panic at `3.484463s`.
- Reverted temporary `kernel_power_off()` trap in `kernel/reboot.c`.
- Added `if (!mt_scp_pll) return -ENODEV;` guard in `scp_pll_ctrl_set()`
  (`drivers/misc/mediatek/scp/cm4/scp_dvfs.c`).
- Moved `scp_init` from `device_initcall_sync` to `late_initcall_sync`
  (`drivers/misc/mediatek/scp/cm4/v01/scp_helper.c`) so `deferred_probe_initcall`
  runs first and `scp_dvfs` can probe.
- Rebuilding `Image.gz` (`-j10`), flashing, and rebooting to test.

### 2026-12-30 — BTIF_init passed; found & fixed wait_scp_dvfs_init_done loop

- `expdb-test9.bin` (`#9`) confirmed `BTIF_init` passed and the kernel
  stalled in `drivers/misc/mediatek/scp/cm4/scp_dvfs.c` (`wait_scp_dvfs_init_done`).
- Root cause: `wait_scp_dvfs_init_done()` has an infinite
  `while (g_scp_dvfs_init_flag != 1)` loop that prints `"SCP dvfs driver init fail"`
  and `WARN_ON(1)` every 1 ms after `count > 3000` without ever returning.
- Fix: added `return;` after `WARN_ON(1);` in `wait_scp_dvfs_init_done()`.
- Rebuilding `Image.gz` (`-j10`), flashing, and rebooting to test.

### 2026-12-30 — Found & fixed BTIF_init deadlock at 0.344s

- `initcall_debug` in `console-ramoops-test8.txt` pinpointed the exact hang:
  - `[0.344630] calling BTIF_init+0x0/0xa00`
  - `[0.344849] probe of 1100c000.btif returned -517` (`-EPROBE_DEFER`)
  - `[3.303199] [mtk_net][rtnl_lock]There is no process hold rtnl lock`
- Root cause: `drivers/misc/mediatek/btif/common/mtk_btif.c` had an infinite
  `while (btif_probed == 0) msleep(500);` in `BTIF_init()` (`module_init`),
  which deadlocked PID 1 (`swapper/0`) whenever `1100c000.btif` deferred.
- Fix: bounded the `btif_probed` wait (`20 * 50ms`) and moved `BTIF_init`
  from `module_init` to `late_initcall`.
- Rebuilding `Image.gz` (`-j10`), flashing, and rebooting to test.

### 2026-12-30 — efuse_cell fix passed 0.232s; initcall hang at 0.320s

- `_mt_cpufreq_get_cpu_level()` fix resolved the `0.232s` crash: kernel
  booted past `cpuhvfs_pvt_tbl_create`, `ion_init`, `spmfw_init`,
  `populate_rootfs`, `gpufreq`, `PPM`, `DISP`, `atf_log`, and `aed_init`
  (`0.320846s`).
- `console-ramoops-2` then shows a 3-second stall (`[3.297020] [mtk_net][rtnl_lock]There is no process hold rtnl lock`),
  indicating `swapper/0` hung in an initcall right after `aed_init`.
- Repacking `stock-4.19-boot.img` with `initcall_debug` in `--cmdline` to
  capture the exact hanging initcall in `console-ramoops`.

### 2026-12-30 — Root cause of 0.232s panic found in cpufreq_v1 (efuse_cell)

- Passing `ramoops.*` directly in `--cmdline` (since LK only passes it for
  recovery) captured the full 4.19.325 log in `console-ramoops-2`.
- Panic at `0.232194s`:
  - `_mt_cpufreq_get_cpu_level()` (`drivers/misc/mediatek/base/power/cpufreq_v1/src/mach/mt6761/mtk_cpufreq_platform.c`)
    failed `nvmem_cell_get(&pdev->dev, "efuse_segment_cell")` on the 4.9
    DTB and returned `PTR_ERR(efuse_cell)` (`-2` / `0xfffffffe` as `unsigned int`).
  - `cpuhvfs_pvt_tbl_create()` then indexed `xrecordTbl[0xfffffffe]`,
    causing an out-of-bounds paging fault at `cpuhvfs_pvt_tbl_create+0xb4/0x1a0`.
- Fixed `_mt_cpufreq_get_cpu_level()` to `return 0` (matching its `!node`
  and `!pdev` fallbacks) when `efuse_segment_cell` is absent.
- Rebuilding `Image.gz` (`-j10`), repacking `stock-4.19-boot.img` with
  `ramoops.*` in `--cmdline`, flashing, and rebooting to test.

### 2026-12-30 — Power-off isolation tests (boot 3–5)

- Boot 3 (`early kernel_power_off` trap in `kernel/reboot.c`): tablet still
  turned off without hitting `kernel_power_off()`, ruling out software
  `kernel_power_off()` / `mtk_battery_core` / `mtk_power_misc` shutdowns.
- Boot 4 (`cpuhvfs_pre_module_init5` skipped in `mtk_cpufreq_hybrid.c`):
  tablet still turned off.
- Boot 5 (`regulator_init_complete` skipped in `drivers/regulator/core.c`):
  tablet still turned off.
- All temporary diagnostic edits reverted. Note: `expdb` (`mrdump`) does not
  capture cold power-offs on subsequent boots (`4.19.325` only appeared in
  `expdb.bin` from boot 1, stopping at `VFS: Dquot-cache` / ~223 ms).

### 2026-12-30 — Synced 4.19-common branch to GitHub

- Created clean non-shallow 2-commit history on `port/acer-common`
  (`1e112cbfe` donor `3238d420c` import + `9ff289891` 6-file common changes:
  `acer_t482l_ili9881` driver, `mt65xx_lcm_list.c`/`.h`, `acer_t482l_defconfig`,
  `anykernel/anykernel.sh`; zero build artifacts).
- Pushed `port/acer-common` to `4.19-common` on
  `git@github.com:ikaris375/acer-one-8-t482l-kernel-4.19-common.git` (`exit 0`).

### 2026-12-30 — Disable MTK_DVFSRC & enable PSTORE_PMSG (boot debug)

- Observed `expdb-debug.bin` had only TWRP 4.9 logs (mrdump did not capture
  cold power-off), and `console-ramoops` still held the prior 4.9 reboot
  (4.19 had `# CONFIG_PSTORE_PMSG is not set`, whereas 4.9 has
  `CONFIG_PSTORE_PMSG=y` matching LK's `ramoops.pmsg_size=0x10000`).
- Also noted 4.9 does NOT enable `CONFIG_MTK_DVFSRC`, whereas 4.19's
  `dvfsrc-opp-mt6761.c` runs `dvfsrc_opp_init5s` / `spmfw_init5s` right
  after `dquot_init5` (where 4.19 stopped in `expdb.bin`) and issues
  `MTK_SIP_VCOREFS_CONTROL` / `MTK_SIP_KERNEL_SPM_ARGS` SMCs.
- Updated `acer_t482l_defconfig`: enabled `CONFIG_PSTORE_PMSG=y` and
  disabled `CONFIG_MTK_DVFSRC` (`# CONFIG_MTK_DVFSRC is not set`).
- Rebuilt `build/common` with `-j10` (`exit 0`, 23s), repacked
  `build/common/stock-4.19-boot.img`, flashed to `/dev/block/by-name/boot`,
  cleared `pstore`/`expdb`, and rebooted for test.

### 2026-12-30 — First boot test turned off; expdb.bin analysis & initcall_debug

- First boot attempt powered off; user forced reboot to TWRP.
- `pstore` (`console-ramoops`) had only prior `4.9.190` reboot logs (DRAM
  lost or `4.19` died before `ramoops` logged).
- `expdb.bin` (`0x12d1e77..0x12dde19`, ~49 KB) captured `4.19.325` boot up
  to `VFS: Dquot-cache hash table entries: 512` (`dquot_init5`, ~223 ms),
  with non-fatal warnings earlier in `gic_irq_domain_translate` and
  `version_sysfs_builtin` (`/module/tee/version` duplicate).
- Built `build/common/stock-4.19-debug-boot.img` with `initcall_debug loglevel=8`
  in cmdline to pinpoint the exact initcall after `dquot_init5`.

### 2026-12-30 — Flashed stock-4.19-boot.img & rebooted for first boot test

- Pushed `build/common/stock-4.19-boot.img` (`13,332,480` B) to `/tmp/` and
  flashed to `/dev/block/by-name/boot` (`3255` 4K blocks).
- Cleared `/sys/fs/pstore/*` and `/dev/block/by-name/expdb`, synced, and
  rebooted (`adb reboot`). Awaiting boot result / `adb` / `pstore` logs.

### 2026-12-30 — Stock ROM boot backup, vendor .ko audit & stock-4.19-boot.img

- Pulled `/dev/block/by-name/boot` from the stock ROM into
  `stock/stock-boot.img` (32 MiB).
- Verified `stock/stock-boot.img` has header v2, no AVB footer, and
  byte-for-byte identical `ramdisk` (`a06891fc...`) and `dtb` (`ae62e795...`)
  to `stock/los17-boot.img`.
- Inspected `/vendor/lib/modules/` on the stock ROM: contains 8 external
  4.9 `.ko` modules (`wmt_drv.ko`, `wlan_drv_gen4m.ko`, `bt_drv.ko`,
  `fmradio_drv.ko`, `gps_drv.ko`, `wmt_chrdev_wifi.ko`, `fpsgo.ko`, `met.ko`).
  Core kernel boot/display/touch/storage/USB/audio do not depend on these,
  though Wi-Fi/BT/GPS/FM will require matching 4.19 modules after boot.
- Prepared `build/common/stock-4.19-boot.img` (13 MiB) ready to flash to
  `/dev/block/by-name/boot` and test-boot.

### 2026-12-30 — Test target changed to Stock ROM

- User switched the device to the **stock ROM** and wants the common
  4.19.325 kernel to boot the stock ROM.
- Next: connect to the device (`adb`/`fastboot`), back up the stock ROM's
  `boot.img`, check `/vendor/lib/modules` for stock `.ko` ABI requirements,
  and repack `stock-boot.img` with `build/common/arch/arm64/boot/Image.gz`.

### 2026-12-30 — Fastboot drop root cause (AVBf footer on recovery)

- `adb reboot recovery` dropped to `fastboot` (`unlocked: yes`).
- Checked `stock/recovery.img` vs `stock/los17-boot.img`:
  - `stock/recovery.img` has an `AVBf` footer at `0x1ffffc0` (`33554432 - 64`),
    which `mkbootimg` did not preserve in `build/fixed-recovery.img` (and
    `avbtool` is not installed on the host).
  - `stock/los17-boot.img` has NO AVB footer, so `build/common/los17-4.19-boot.img`
    does not need an AVB footer.

### 2026-12-30 — Fixed TWRP ramdisk VINTF manifest & flashed recovery

- Backed up `/dev/block/by-name/recovery` to `stock/recovery.img` (32 MiB).
- Pulled `/system/etc/vintf/manifest.xml` (3,027 B, containing
  `android.hidl.manager@1.2::IServiceManager/default`) from `/dev/block/dm-1`
  (`system`) into `build/recovery-ramdisk/system/etc/vintf/manifest.xml`.
- Repacked `build/fixed-recovery.img` (28,887,040 B, header v2 with
  `recovery_dtbo` and `dtb`), flashed to `/dev/block/by-name/recovery`, and
  rebooted to recovery.

### 2026-12-30 — TWRP hang root cause (VINTF / hwservicemanager SIGABRT)

- Inspected live recovery (`Linux 4.9.190+ #2`) via `adb shell` (`dmesg`,
  `logcat -d`, `/tmp/recovery.log`).
- Root cause of the TWRP boot-screen hang/restart loop:
  `hwservicemanager` fails with `Cannot fetch /system/etc/vintf/manifest.xml`
  and `Cannot find entry android.hidl.manager@1.2::IServiceManager/default`,
  causing `recovery` to abort during `fscrypt_initialize_systemwide_keys`
  with `Check failed: serviceManager Could not retrieve ServiceManager`
  (`Fatal signal 6 (SIGABRT)` every ~5s).
- Note: `build/common/los17-4.19-boot.img` is already repacked and ready to
  flash via `fastboot` or `adb` without needing TWRP's UI.

### 2026-12-30 — TWRP hang diagnosis & direct boot.img repack

- Observed TWRP (`twrp_T482L`) restarting/hanging on boot screen (`load average: 16.10`,
  `/tmp/recovery.log` stops at `I:File Based Encryption is present`). Nothing had
  been flashed to `boot` yet.
- Unpacked `stock/los17-boot.img` with `unpack_bootimg` and repacked it with
  `build/common/arch/arm64/boot/Image.gz` using `mkbootimg` into
  `build/common/los17-4.19-boot.img` (13 MiB, header v2, OS 10.0.0, patch
  2023-02, preserving LOS 17 ramdisk `802,911` B and DTB `92,237` B).
- Ready to test/flash via `fastboot` (non-destructive `fastboot boot` first
  if supported, or `fastboot flash boot`), with `stock/los17-boot.img` as backup.

### 2026-12-30 — Boot backup, AK3 packaging & ready to flash (Steps 5–6)

- Rebuilt `build/common` with `CONFIG_SND_SOC_AW87519=y` (`-j10`, `exit 0`, 20s).
- Connected to 2 GB Acer One 8 T4-82L in TWRP (`0123456789ABCDEF`):
  - Backed up `/dev/block/by-name/boot` (`/dev/block/mmcblk1p30`) to
    `stock/los17-boot.img` (32 MiB).
  - Inspected `stock/los17-boot.img`: `hdr_ver=2`, `page_size=2048`,
    kernel gzip (`11,971,396` B, no appended FDT), ramdisk (`802,911` B),
    separate `dtb` (`92,237` B @ `0x47880000`).
  - Verified `/vendor/lib/modules` is absent on LOS 17 (`NO_VENDOR_MODULES`),
    so external vendor `.ko` ABI mismatches do not block this test.
- Updated `kernels/acer-4.19/anykernel/anykernel.sh`:
  - Changed `IS_SLOT_DEVICE=1` to `IS_SLOT_DEVICE=auto` (for non-A/B `boot`
    on 2 GB and A/B if applicable).
  - Updated `supported.versions=10 - 16` so it flashes on LOS 17 (Android 10).
- Packaged `build/common/Acer-T482L-Common-4.19.325-AK3.zip` (15 MiB) using
  `tools/AnyKernel3` and pushed it to `/tmp/Acer-T482L-Common-4.19.325-AK3.zip`
  on the device. Ready to flash in TWRP.

### 2026-12-30 — Hardware parity audit & AW87519 fix (Step 4)

- Touch (`GSLX68X` vs `gslX680`):
  - Verified `TP_COMPATIBLE` in `GSLX68X/mtk_gslX680.c` is only defined when
    `CONFIG_MID_ITEMS_SUPPORT` is enabled (it is unset in
    `acer_t482l_defconfig`). Thus `mtk_gslX680.c` uses `GSLX680_FW` from
    `mtk_gslX680.h` (which matches 4.9 byte-for-byte) and matches both
    `mediatek,cap_touch` and `mediatek,silead_touch`.
  - `gsl_point_id_point_active_pen_no_gesture.c` is identical in size (74,806 B).
- Connectivity (`CONSYS_6761`):
  - `CONFIG_MTK_COMBO_CHIP="CONSYS_6761"`, `MTK_COMBO_WIFI=y`,
    `MTK_COMBO_BT=y`, `MTK_COMBO_GPS=y`, `MTK_BTIF=y` match between 4.9 and 4.19.
- Audio PA (`AW87519`):
  - 4.9 enables `CONFIG_SND_SOC_AW87519=y`; 4.19 had it unset.
  - Verified `aw87519_amp_lch_on()`/`off()` safely return early if `aw87519 == NULL`
    (when not present in DT/I2C). Enabled `CONFIG_SND_SOC_AW87519=y` in
    `acer_t482l_defconfig` and rebuilding `build/common` with `-j10`.
- Live device check (briefly seen in TWRP `twrp_T482L`, 2 GB variant):
  - `MemTotal: 1903404 kB`, `/dev/block/by-name/boot -> /dev/block/mmcblk1p30`
    (non-A/B `boot` partition; note `anykernel/anykernel.sh` currently has
    `IS_SLOT_DEVICE=1`).
- Host tools verified: `/usr/bin/adb`, `/usr/bin/fastboot`, `/usr/bin/zip`.
- Next: Step 5 — package AnyKernel3 zip, check DTB/boot compatibility when
  device reconnects, and prepare for flashing.

### 2026-12-30 — Dual-panel (JD9365 + ILI9881) integration & build (Step 3)

- Copied `drivers/misc/mediatek/lcm/acer_t482l_ili9881/` from
  `kernels/acer-4.9` into `kernels/acer-4.19` on branch `port/acer-common`
  and removed the 5 unsupported `backlight_cust` field assignments in
  `acer_t482l_ili9881.c`.
- Verified `drivers/misc/mediatek/lcm/Makefile` and
  `drivers/misc/mediatek/video/mt6765/videox/disp_lcm.c` (`disp_lcm_probe`):
  - Setting `CONFIG_CUSTOM_KERNEL_LCM="jd9365_dy080018_iwxim31a_a1_wxga_boe8 acer_t482l_ili9881"`
    compiles both panel drivers and defines both preprocessor macros.
  - When `_lcm_count() > 1`, `disp_lcm_probe()` iterates `lcm_driver_list[]`
    and selects the driver matching `plcm_name` supplied by LK
    (`jd9365_dy080018_iwxim31a_a1_wxga_boe8` or
    `ili9881_bns080h030hd981d31d_wxga_hsd8`).
- Updated `mt65xx_lcm_list.h` and `mt65xx_lcm_list.c` to conditionally
  declare and register both `jd9365_dy080018_iwxim31a_a1_wxga_boe8_lcm_drv`
  and `acer_t482l_ili9881_lcm_drv` in `lcm_driver_list[]`.
- Updated `arch/arm64/configs/acer_t482l_defconfig` with both panels in
  `CONFIG_CUSTOM_KERNEL_LCM` and built `build/common` with `-j10`
  (`exit 0`, 2m26s, `Image.gz` 12M, 11 modules).
- Verified via `llvm-nm` that `build/common/vmlinux` links both
  `acer_t482l_ili9881_lcm_drv` and
  `jd9365_dy080018_iwxim31a_a1_wxga_boe8_lcm_drv` in `lcm_driver_list`.
- Initial Step 4 parity notes (4.9 vs 4.19 `acer_t482l_defconfig`):
  - `mtk_gslX680.h` SHA256 is identical (`1c3294146c7ea85339703b57e39d83fe7e2965aca1b5feda8939ff723120a0d9`).
  - Camera (`ov8858_mipi_raw`, `gc2385_mipi_raw`) and accelerometer/ALSPS
    are enabled in both.
  - Audio PA: 4.9 enables `CONFIG_SND_SOC_AW87519=y`, whereas 4.19
    `acer_t482l_defconfig` has `# CONFIG_SND_SOC_AW87519 is not set`
    (driver exists at `sound/soc/mediatek/aw87519/`).
- Next: Step 4 — finish 4.9 vs 4.19 hardware parity audit (touch `mtk_tpd.c`,
  AW87519 audio PA, battery/charger, Wi-Fi/BT, memory/CMA).

### 2026-12-30 — Test target note (LineageOS 17)

- User is flashing LineageOS 17 (with inbuilt 4.9 kernel) as the initial
  hardware test target for the common 4.19.325 kernel.
- Implications to verify before/during testing: DTB compatibility when
  swapping `Image.gz` into the LOS 17 boot image, and whether LOS 17 relies
  on any external 4.9 vendor `.ko` modules.

### 2026-12-30 — Baseline build & config/ABI audit (Step 2)

- Configured `acer_t482l_defconfig` out-of-tree in `build/baseline` and
  built `Image.gz` (12M), `vmlinux` (42M), `Module.symvers` (675K), and 11
  modules (`exit 0`, 2m52s).
- Build warnings observed:
  - Kconfig: `MTK_SECURE_MEM_SUPPORT` unmet direct dependencies (selected by
    `MTK_ANDROID_DEFAULT_SETTING`).
  - Modpost: 1 section mismatch; duplicate symbol exports in
    `mt6359_battery` (`US720RY_NTC_TEMP`) and `mt6359-accdet`
    (`accdet_read_audio_res`, `accdet_late_init`, due to
    `CONFIG_SND_SOC_MT6357_ACCDET=y` + `CONFIG_SND_SOC_MT6359_ACCDET=m`).
- Panel bias (`lcm_pmic.c`) audit:
  - Both `kernels/acer-4.19` and `kernels/acer-4.9` guard real
    `dsv_pos`/`dsv_neg` regulator calls behind
    `CONFIG_RT5081_PMU_DSV || CONFIG_MT6370_PMU_DSV`.
  - Neither flag is set in `build/baseline/.config` OR in the 4.9 reference
    `kernels/acer-4.9/arch/arm64/configs/acer_t482l_defconfig`. Thus, the
    `return 0` stubs in `lcm_pmic.c` match the 4.9 hardware reference.
- Touch selector audit in `build/baseline/.config`:
  - `CONFIG_TOUCHSCREEN_MTK_GSLX68X=y` and
    `# CONFIG_TOUCHSCREEN_HIMAX_CHIPSET_8789P1_8185P3 is not set`, matching
    4.9 (`GTP_RST_PORT=0`, `GTP_INT_PORT=1`).
- Donor CI & packaging audit (`.github/workflows/build.yml`,
  `anykernel/anykernel.sh`):
  - `anykernel.sh` performs a kernel-only swap (`magiskboot unpack`/`repack`
    replacing only `Image.gz`), preserving the target boot image's ramdisk
    and DTB.
- Vendor `.ko` ABI audit (`scripts/acer_t482l_vendor_ko_syms.txt` vs
  `build/baseline/Module.symvers`):
  - `CONFIG_MODVERSIONS=y`, `# CONFIG_MODULE_FORCE_LOAD is not set`.
  - All 9 listed vendor modules have CRC diffs against baseline
    `Module.symvers` (e.g. `wmt_drv.ko`: 152/244 exact, 92 CRC diffs;
    `wlan_drv_gen4m.ko`: 159/303 exact, 122 CRC diffs, 22 in `wmt_drv.ko`;
    `bt_drv_connac1x.ko`: 58/102 exact, 25 CRC diffs, 19 in `wmt_drv.ko`;
    `fpsgo.ko`: 56/59 exact, 3 CRC diffs). Note for Step 5/6 when testing
    against stock vendor modules.
- Next: Step 3 — port `acer_t482l_ili9881` into `port/acer-common` and
  investigate dual-panel (JD9365 + ILI9881) coexistence in a single build.

### 2026-12-30 — Local workspace & toolchain setup (Step 1)

- Cloned `kernel_acer_t482l` (`upstream-4.19.325`, HEAD `3238d420c`) into
  `kernels/acer-4.19` and created branch `port/acer-common`.
- Cloned `acer-one-8-t482l-kernel-4.9` (HEAD `ff358b0f0`) into `kernels/acer-4.9`.
- Downloaded and extracted AOSP Clang `r383902` (11.0.1) into
  `toolchains/clang-r383902/`.
- Verified host `aarch64-linux-gnu-as` and `arm-linux-gnueabihf-as` (GNU Binutils 2.46)
  and created `toolchains/clang-tools/as -> /usr/bin/aarch64-linux-gnu-as`.
- Build policy: use `-j10` (10 parallel jobs, not all 14 cores) for local builds
  going forward (initial baseline build was already started with `-j14`).
- Next: Step 2 — run the baseline `acer_t482l_defconfig` out-of-tree build
  (`build/baseline`) and audit config/warnings.

### 2026-12-30 — Scope update & local restart

- Updated project goal: focus on a common Linux 4.19.325 kernel source tree
  supporting both Acer One 8 T4-82L variants, rather than OxygenOS 16
  specifically.
- Recorded loss of the prior server (`~/acer-oos16`), toolchains, builds, and
  extracted ROM/stock images; reset workspace to local
  `/run/media/ikaris/Workspace/kernel-4.19`.
- Replaced the server-dependent resume steps with a fresh local roadmap
  while preserving all prior technical findings for reference.

### Clarification of earlier notes

The copied ILI9881 driver does not call an elink,lcm lookup or
lcm_init_gpios. Earlier suggestions about that lookup were incorrect.
The real code uses the display utility reset callback and bias helpers.
Absence of a searched DT string alone is insufficient to diagnose a fault.
