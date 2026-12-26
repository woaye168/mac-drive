/* RTL8188EU only. Included at the end of rtwn_seq.c, in place of its loader.
 * Reference sequencing: Linux v6.15 rtl8xxxu/{8188e,core}.c. The 8188EU
 * starts its MCU via SYS_FUNC_EN. The optional 88E wrapper sequence follows
 * rtl8188eus af3bf004, rtl8188e_hal_init.c:_8051Reset88E, not a USB reset.
 * Do not rewrite the status byte just to select a page.
 */
#ifdef RTL8188E_MCU_IO
static int mcu_io_8188e(rtwn_read_fn rd, rtwn_write_fn wr, void *ctx, int enable)
{
    uint8_t ctl, io, observed;
    if (rd(ctx, R92C_RSV_CTRL, &ctl, 1) || ctl == 0xff)
        return -1;
    ctl &= ~0x02;
    if (wr(ctx, R92C_RSV_CTRL, &ctl, 1) ||
        rd(ctx, R92C_RSV_CTRL + 1, &io, 1) || io == 0xff)
        return -1;
    io = (io & ~0x08) | (enable ? 0x08 : 0);
    if (wr(ctx, R92C_RSV_CTRL + 1, &io, 1) ||
        rd(ctx, R92C_RSV_CTRL + 1, &observed, 1) || observed == 0xff ||
        ((observed ^ io) & 0x08))
        return -1;
    return 0;
}
#endif

static int cpu_8188e(rtwn_read_fn rd, rtwn_write_fn wr, void *ctx, int restart)
{
#ifdef RTL8188E_FRESH_START
    /* 8188EU: access the CPU enable byte only. Verify both edges. */
    const uint16_t addr = R92C_SYS_FUNC_EN + 1;
    const uint8_t mask = R92C_SYS_FUNC_EN_CPUEN >> 8;
    uint8_t value, actual;
    if (rd(ctx, addr, &value, 1) || value == 0xff)
        return -1;
    if (restart) {
#ifdef RTL8188E_MCU_IO
        if (mcu_io_8188e(rd, wr, ctx, 0))
            return -1;
#endif
        value &= ~mask;
        if (wr(ctx, addr, &value, 1) || rd(ctx, addr, &actual, 1) || (actual & mask))
            return -1;
#ifdef RTL8188E_MCU_IO
        if (mcu_io_8188e(rd, wr, ctx, 1))
            return -1;
#endif
    }
    value |= mask;
    if (wr(ctx, addr, &value, 1) || rd(ctx, addr, &actual, 1) ||
        actual == 0xff || !(actual & mask))
        return -1;
    return 0;
#else
    uint8_t sys[2];
    if (rd(ctx, R92C_SYS_FUNC_EN, sys, 2) || (sys[0] == 0xff && sys[1] == 0xff))
        return -1;
    if (restart) {
        sys[1] &= ~(R92C_SYS_FUNC_EN_CPUEN >> 8);
        if (wr(ctx, R92C_SYS_FUNC_EN, sys, 2))
            return -1;
    }
    sys[1] |= R92C_SYS_FUNC_EN_CPUEN >> 8;
    return wr(ctx, R92C_SYS_FUNC_EN, sys, 2);
#endif
}

static int fw_wait_8188e(rtwn_seq_result_t *r, rtwn_read_fn rd, void *ctx,
                        uint8_t flag, int timeout_step)
{
    uint8_t status;
    for (int i = 0; i < 1000; ++i) {
        if (rd(ctx, R92C_MCUFWDL, &status, 1) || status == 0xff) {
            r->step = -3;
            return -1;
        }
        r->mcuwdl = status;
        if (status & flag)
            return 0;
        RTWN_DELAY_MS(1);
    }
    r->step = timeout_step;
    return -1;
}

int rtwn_seq_load_firmware(rtwn_seq_result_t *r, rtwn_read_fn rd,
    rtwn_write_fn wr, void *ctx, const uint8_t *fw, uint32_t fwlen)
{
    const uint16_t dl = R92C_MCUFWDL;
    uint8_t status, bank;
    r->fw_ok = 0;
    r->fwlen = 0;
    r->step = -4;
    /* Pinned linux-firmware image: header signature, version and payload length. */
    if (fwlen != 15262 || fw[0] != 0xe1 || fw[1] != 0x88 || fw[4] != 28 ||
        fw[5] || (uint32_t)(fw[12] | (fw[13] << 8)) != fwlen - 32)
        return -1;
    fw += 32;
    uint32_t remaining = fwlen - 32;
#ifdef RTL8188E_EXIT_IOL
    /* Direct EFUSE mode does not need the initialization offload ROM.
     * rtl8188eus af3bf004 iol_mode_enable(false): SYS_CFG byte 0, bit 7.
     * Only on the identified normal Cut D, and only if already asserted. */
    uint8_t cfg[4], check;
    r->step = -13;
    if (rd(ctx, R92C_SYS_CFG, cfg, sizeof(cfg)) || cfg[0] == 0xff ||
        (cfg[1] >> 4) != 3 || (cfg[2] & 0x80))
        return -1;
    r->fw_iol = 1;
    if (cfg[0] & 0x80) {
        r->fw_iol = 2;
        cfg[0] &= 0x7f;
        if (wr(ctx, R92C_SYS_CFG, cfg, 1) || rd(ctx, R92C_SYS_CFG, &check, 1) ||
            (check & 0x80))
            return -1;
        r->fw_iol = 3;
    }
#endif
    r->step = -3;
    if (cpu_8188e(rd, wr, ctx, 0) || rd(ctx, dl, &status, 1) || status == 0xff)
        return -1;
#ifdef RTL8188E_FRESH_START
    r->fw_before = status;
    /* A failed boot can leave RDY set without RAM_DL_SEL. A new transfer
     * must not carry that stale handoff into the next download. */
    if (status & (R92C_MCUFWDL_RAM_DL_SEL | R92C_MCUFWDL_RDY |
                  R92C_MCUFWDL_WINTINI_RDY | R92C_MCUFWDL_EN)) {
#else
    if (status & R92C_MCUFWDL_RAM_DL_SEL) {
#endif
        status = 0;
        if (wr(ctx, dl, &status, 1) || cpu_8188e(rd, wr, ctx, 1))
            return -1;
    }
    if (rd(ctx, dl, &status, 1) || status == 0xff)
        return -1;
#ifdef RTL8188E_FRESH_START
    r->fw_clear = status;
    if (status & (R92C_MCUFWDL_RDY | R92C_MCUFWDL_WINTINI_RDY | R92C_MCUFWDL_EN)) {
        r->step = -6;
        return -1;
    }
#endif
    status |= R92C_MCUFWDL_EN;
    if (wr(ctx, dl, &status, 1))
        return -1;
    if (rd(ctx, dl + 2, &bank, 1) || bank == 0xff)
        goto abort_upload;
    bank &= ~(R92C_MCUFWDL_ROM_DLEN >> 16);
    if (wr(ctx, dl + 2, &bank, 1) || rd(ctx, dl, &status, 1) ||
        status == 0xff || !(status & R92C_MCUFWDL_EN))
        goto abort_upload;
    status |= R92C_MCUFWDL_CHKSUM_RPT;
    if (wr(ctx, dl, &status, 1))
        goto abort_upload;
#ifdef RTL8188E_FRESH_START
    if (rd(ctx, dl, &status, 1) || status == 0xff)
        goto abort_upload;
    r->fw_begin = status;
#ifdef RTL8188E_VERIFY_PAGES
    /* N2C saw 0x05 even with no data. Test the data, not an assumed idle checksum. */
    if ((status & (R92C_MCUFWDL_EN | R92C_MCUFWDL_RDY | R92C_MCUFWDL_WINTINI_RDY)) != R92C_MCUFWDL_EN) {
#else
    if ((status & (R92C_MCUFWDL_EN | R92C_MCUFWDL_CHKSUM_RPT)) != R92C_MCUFWDL_EN) {
#endif
        r->step = -7;
        goto abort_upload;
    }
#endif

    for (unsigned page = 0; remaining; ++page) {
        bank = (bank & 0xf8) | page;
        if (wr(ctx, dl + 2, &bank, 1))
            goto abort_upload;
#ifdef RTL8188E_VERIFY_PAGES
        uint8_t selected;
        if (rd(ctx, dl + 2, &selected, 1))
            goto abort_upload;
        if ((selected & 0x0f) != page) {
            r->step = -8;
            goto abort_upload;
        }
        const uint8_t *page_start = fw;
#endif
        unsigned off = 0;
        while (off < R92C_FW_PAGE_SIZE && remaining) {
            unsigned n = R92C_FW_PAGE_SIZE - off;
            if (n > remaining) n = remaining;
            if (n > 196) n = 196;
            if (wr(ctx, R92C_FW_START_ADDR + off, fw, n)) {
                r->step = -5;
                goto abort_upload;
            }
            fw += n;
            off += n;
            remaining -= n;
            r->fwlen += n;
#ifdef RTL8188E_VERIFY_PAGES
            if (r->fwlen == 196) {
                if (rd(ctx, dl, &status, 1) || status == 0xff || !(status & R92C_MCUFWDL_EN))
                    goto abort_upload;
                r->fw_first = status;
            }
#endif
        }
#ifdef RTL8188E_VERIFY_PAGES
        /* The window is banked. Verify before changing bank, without logging bytes. */
        if (rd(ctx, dl, &status, 1) || status == 0xff || !(status & R92C_MCUFWDL_EN))
            goto abort_upload;
        r->fw_pages[page] = status;
        for (unsigned pos = 0; pos < off;) {
            uint8_t sample[64];
            unsigned n = off - pos;
            if (n > sizeof(sample)) n = sizeof(sample);
            if (rd(ctx, R92C_FW_START_ADDR + pos, sample, n)) {
                r->step = -9;
                goto abort_upload;
            }
            if (memcmp(sample, page_start + pos, n)) {
                /* A short control read distinguishes a width limitation from a data mismatch. */
                uint8_t word[4];
                unsigned count = n < sizeof(word) ? n : sizeof(word);
                if (rd(ctx, R92C_FW_START_ADDR + pos, word, count))
                    r->step = -9;
                else if (!memcmp(word, page_start + pos, count))
                    r->step = -10;
                else
                    r->step = -11;
                goto abort_upload;
            }
            pos += n;
            r->fw_checked += n;
        }
#endif
    }
    if (rd(ctx, dl, &status, 1) || status == 0xff)
        goto abort_upload;
    status &= ~(R92C_MCUFWDL_EN | R92C_MCUFWDL_CHKSUM_RPT);
    if (wr(ctx, dl, &status, 1) ||
        fw_wait_8188e(r, rd, ctx, R92C_MCUFWDL_CHKSUM_RPT, -1))
        return -1;
#ifdef RTL8188E_FRESH_START
    /* Match the 8188EU 32-bit handoff, preserving the page and control bytes. */
    uint8_t control[4];
    if (rd(ctx, dl, control, 4) || control[0] == 0xff || (control[0] & R92C_MCUFWDL_EN) ||
        !(control[0] & R92C_MCUFWDL_CHKSUM_RPT))
        return -1;
    r->fw_uploaded = control[0];
    control[0] = (control[0] & ~R92C_MCUFWDL_WINTINI_RDY) | R92C_MCUFWDL_RDY;
    if (wr(ctx, dl, control, 4))
        return -1;
    if (cpu_8188e(rd, wr, ctx, 1)) {
#ifdef RTL8188E_MCU_IO
        r->step = -12;
#endif
        return -1;
    }
    if (rd(ctx, dl, &r->fw_started, 1) || r->fw_started == 0xff ||
        fw_wait_8188e(r, rd, ctx, R92C_MCUFWDL_WINTINI_RDY, -2))
        return -1;
#else
    status = (r->mcuwdl & ~(R92C_MCUFWDL_WINTINI_RDY | R92C_MCUFWDL_CHKSUM_RPT)) |
             R92C_MCUFWDL_RDY;
    if (wr(ctx, dl, &status, 1) || cpu_8188e(rd, wr, ctx, 1) ||
        fw_wait_8188e(r, rd, ctx, R92C_MCUFWDL_WINTINI_RDY, -2))
        return -1;
#endif
    r->fw_ok = 1;
    r->fwlen = fwlen;
    r->step = 5;
    return 0;

abort_upload:
    /* Best effort: leave download mode, never arm a partial image. */
    if (!rd(ctx, dl, &status, 1) && status != 0xff) {
        status &= ~(R92C_MCUFWDL_EN | R92C_MCUFWDL_RDY | R92C_MCUFWDL_CHKSUM_RPT);
        wr(ctx, dl, &status, 1);
    }
    return -1;
}
