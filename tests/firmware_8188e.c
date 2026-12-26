/* Standalone register model. No USB, actual firmware or driver required. */
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#define R92C_SYS_FUNC_EN 2
#define R92C_SYS_FUNC_EN_CPUEN 0x0400
#define R92C_RSV_CTRL 0x1c
#define R92C_SYS_CFG 0xf0
#define R92C_MCUFWDL 0x80
#define R92C_MCUFWDL_EN 1
#define R92C_MCUFWDL_RDY 2
#define R92C_MCUFWDL_CHKSUM_RPT 4
#define R92C_MCUFWDL_WINTINI_RDY 0x40
#define R92C_MCUFWDL_RAM_DL_SEL 0x80
#define R92C_MCUFWDL_ROM_DLEN 0x80000
#define R92C_FW_PAGE_SIZE 4096
#define R92C_FW_START_ADDR 0x1000
#define RTWN_DELAY_MS(ms) ((void)(ms))
typedef int (*rtwn_read_fn)(void *,uint16_t,void *,uint16_t);
typedef int (*rtwn_write_fn)(void *,uint16_t,const void *,uint16_t);
typedef struct { int step,fw_ok; uint32_t fwlen,mcuwdl;
    uint8_t fw_before,fw_clear,fw_begin,fw_uploaded,fw_started;
    uint8_t fw_first,fw_pages[4];
    uint8_t fw_iol;
    uint32_t fw_checked;
} rtwn_seq_result_t;
#include "../drivers/rtl8188eu-airport/firmware_8188e.c"

static uint8_t image[15262] = {0xe1,0x88,[4]=28,[12]=0x7e,[13]=0x3b};
typedef struct {
    uint8_t sys[2],status,page;
    unsigned offset,resets,transactions,fail_at;
    int no_checksum,no_start,invalid_read,stale,stuck_checksum;
    int bad_bank,corrupt,wide_error;
    unsigned checked;
    uint8_t ram[15230];
    uint8_t rsv,io,edge,stuck_io;
    uint8_t cfg[4],stuck_iol,iol_writes;
} model;

static int read_reg(void *ctx,uint16_t addr,void *buf,uint16_t len)
{
    model *m=ctx;
    if (++m->transactions==m->fail_at) return -1;
    if (addr==2 && len==2) memcpy(buf,m->sys,2);
    else if (addr==0xf0 && (len==4 || len==1)) memcpy(buf,m->cfg,len);
    else if (addr==0x1c && len==1) *(uint8_t *)buf=m->rsv;
    else if (addr==0x1d && len==1) *(uint8_t *)buf=m->io;
    else if (addr==3 && len==1) *(uint8_t *)buf=m->sys[1];
    else if (addr==0x80 && len==4) memcpy(buf,(uint8_t[]){m->status,0,m->page,0},4);
    else if (addr==0x80 && len==1) *(uint8_t *)buf=m->invalid_read ? 0xff : m->status;
    else if (addr==0x82 && len==1) *(uint8_t *)buf=m->page ^ (m->bad_bank && m->offset==4096);
    else if (addr>=0x1000 && addr+len<=0x2000) {
        const unsigned pos=(m->page&7)*4096u+addr-0x1000;
        assert((m->status&1) && len<=64 && pos+len<=m->offset);
        memcpy(buf,m->ram+pos,len);
        if (m->wide_error && len>4) ((uint8_t *)buf)[5]^=1;
    }
    else assert(0);
    return 0;
}

static int write_reg(void *ctx,uint16_t addr,const void *buf,uint16_t len)
{
    model *m=ctx;
    const uint8_t *v=buf;
    if (++m->transactions==m->fail_at) return -1;
    if ((addr==2 && len==2) || (addr==3 && len==1)) {
        uint8_t high=v[len-1];
        assert((len==1 || v[0]==0x53) && (high&~4)==0x81);
#ifdef RTL8188E_MCU_IO
        if (!(high&4)) {assert(m->edge==1 && !(m->io&8));m->edge=2;}
        else if (m->edge) {assert(m->edge==3 && (m->io&8));m->edge=0;}
#endif
        if (!(m->sys[1]&4) && (high&4)) {
            m->resets++;
            if ((m->status&2) && !m->no_start) m->status|=0x40;
        }
        m->sys[1]=high;
    } else if (addr==0xf0 && len==1) {
        assert((m->cfg[0]&0x80) && *v==(m->cfg[0]&0x7f) && !m->offset && !m->iol_writes);
        m->iol_writes++;
        if (!m->stuck_iol) m->cfg[0]=*v;
    } else if (addr==0x1c && len==1) {
        assert(*v==(m->rsv&~2));m->rsv=*v;
    } else if (addr==0x1d && len==1) {
        assert(!(m->rsv&2) && !((*v ^ m->io)&~8));
        if (*v&8) {assert(m->edge==2 && !(m->sys[1]&4));m->edge=3;}
        else {assert(!m->edge);m->edge=1;}
        if (!m->stuck_io) m->io=*v;
    } else if (addr==0x80 && (len==1 || len==4)) {
        if (len==4) assert(!v[1] && v[2]==m->page && !v[3]);
        if (*v&2) assert(m->offset==sizeof(image)-32 && (m->status&4) && !(m->status&1));
        m->status=(*v&~4) | (m->status&4&~*v);
        if (m->stale) m->status|=2;
        if (m->stuck_checksum) m->status|=4;
    } else if (addr==0x82 && len==1) {
        assert((*v&0xf8)==0xa0 && (*v&7)<4);
        m->page=*v;
    } else {
        assert(addr>=0x1000 && addr+len<=0x2000 && len && len<=196);
        assert((m->sys[1]&4) && (m->status&1));
        assert((unsigned)(m->page&7)*4096+addr-0x1000==m->offset);
        assert(m->offset+len<=sizeof(image)-32 && !memcmp(image+32+m->offset,v,len));
        memcpy(m->ram+m->offset,v,len);
        if (m->corrupt && m->offset==8192) m->ram[m->offset]^=1;
        m->offset+=len;
        if (m->offset==sizeof(image)-32 && !m->no_checksum) m->status|=4;
    }
    return 0;
}

static int load(model *m)
{
    rtwn_seq_result_t r={0};
    int rc=rtwn_seq_load_firmware(&r,read_reg,write_reg,m,image,sizeof(image));
    m->checked=r.fw_checked;
    assert((rc==0)==(r.fw_ok==1) && (rc==0)==(r.step==5));
    return r.step;
}

int main(void)
{
    for (unsigned i=32;i<sizeof(image);i++) image[i]=(uint8_t)(i*7+11);
    model fresh={.sys={0x53,0x81},.page=0xa8,.rsv=0x42,.io=0xf9,.cfg={0xa5,0x30,0,0}};
    model m=fresh;
    assert(load(&m)==5 && m.resets==2 && m.offset==15230);
    unsigned count=m.transactions;
#ifdef RTL8188E_MCU_IO
    assert(!m.edge && m.io==0xf9 && m.rsv==0x40);
#endif
#ifdef RTL8188E_EXIT_IOL
    assert(m.cfg[0]==0x25 && m.iol_writes==1);
    m=fresh; m.cfg[0]=0x25; assert(load(&m)==5 && !m.iol_writes);
    m=fresh; m.stuck_iol=1; assert(load(&m)==-13 && !m.offset && !m.resets);
    m=fresh; m.cfg[1]=0x80; assert(load(&m)==-13 && !m.iol_writes && !m.offset);
    m=fresh; m.cfg[2]=0x80; assert(load(&m)==-13 && !m.iol_writes && !m.offset);
#endif
#ifdef RTL8188E_MCU_IO
    m=fresh; m.stuck_io=1; assert(load(&m)==-12 && !(m.status&0x40));
#endif
    for (unsigned i=1;i<=count;i++) {
        m=fresh; m.fail_at=i;
        int step=load(&m);
        assert(step==-3 || step==-5 || step==-9 || step==-12 || step==-13);
    }
    m=fresh; m.sys[1]|=4; m.status=0x80; assert(load(&m)==5 && m.resets==2);
#ifdef RTL8188E_FRESH_START
    m=fresh; m.sys[1]|=4; m.status=6; assert(load(&m)==5 && m.resets==2);
    m=fresh; m.status=6; m.stale=1; m.sys[1]|=4; assert(load(&m)==-6 && !m.offset);
#ifdef RTL8188E_VERIFY_PAGES
    m=fresh; m.stuck_checksum=1; assert(load(&m)==5 && m.checked==15230);
    m=fresh; m.stuck_checksum=1; m.no_start=1; assert(load(&m)==-2 && m.checked==15230);
    m=fresh; m.bad_bank=1; assert(load(&m)==-8 && m.checked==4096 && !(m.status&3));
    m=fresh; m.corrupt=1; m.stuck_checksum=1; assert(load(&m)==-11 && m.checked==8192 && !(m.status&3));
    m=fresh; m.wide_error=1; assert(load(&m)==-10 && !m.checked && !(m.status&3));
#else
    m=fresh; m.stuck_checksum=1; assert(load(&m)==-7 && !m.offset);
#endif
#endif
    m=fresh; m.no_checksum=1; assert(load(&m)==-1 && !(m.status&3));
    m=fresh; m.no_start=1; assert(load(&m)==-2 && !(m.status&0x40));
    m=fresh; m.invalid_read=1; assert(load(&m)==-3 && !m.offset);
    m=fresh; image[0]=0; assert(load(&m)==-4 && !m.transactions);
    printf("PASS: cold/warm, pages, header, checksum, ready, invalid read, %u injected I/O failures\n",count);
    return 0;
}
