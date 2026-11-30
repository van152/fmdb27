"""Extract static pseudocode from the W4-04 private database."""
import fm27_config as cfg
import w4_03_ida

if __name__ == '__main__':
    w4_03_ida.WORK = cfg.SCRATCH_DIR / 'w4_04_user_migration'
    raise SystemExit(w4_03_ida.main())
