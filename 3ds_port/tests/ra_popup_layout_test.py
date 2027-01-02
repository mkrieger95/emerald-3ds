#!/usr/bin/env python3
"""Compile the real RA popup controls in both preview feature configurations."""
from pathlib import Path
import re
import subprocess
import tempfile
import sys

ROOT = Path(__file__).resolve().parents[2]
source = (ROOT / "3ds_port/src/3ds_bottom_options.inc").read_text(encoding="utf-8")
rows = re.search(r"static const OptRowDef sRowsSystem\[\] = \{(.*?)\n\};", source, re.S).group(1)
assert len(re.findall(r"GAME_ROW\(|EXTRA_ROW\(", rows)) <= 6
assert rows.count('EXTRA_ROW("ra_preview")') == 1
assert 'EXTRA_ROW("ra_vault")' not in rows


def block(start):
    first = source.index("{", start)
    depth = 0
    for i in range(first, len(source)):
        ch = source[i]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if not depth:
                return source[start:i+1]
    raise AssertionError("unclosed C block")


helpers = source[source.index("#define RA_LIST_Y"):source.index("static void DrawRaPopupButtons(")]
layout = block(source.index("static void DrawRaPopupButtons("))
page = block(source.index("static void RaPage("))
draw = block(source.index("static void DrawRaPopup("))
activate = block(source.index("if (sOptPopup == OPT_POPUP_RA) {", source.index("static void ActivateOption(")))
keys = block(source.index("if (sOptPopup == OPT_POPUP_RA) {", source.index("static void PopupKeys(")))
fixture = r'''
#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <string.h>
#include <stdint.h>
#include <stdio.h>
typedef unsigned short u16;
typedef unsigned char u8;
typedef struct { bool met, unsupported; char title[96], progress[24]; } CtrRaRow;
typedef struct { int unused; } ViewState;
enum { POP_X=10, POP_Y=42, POP_W=300, POP_H=156, POP_BUTTON_Y=168,
       HIT_YES=1, HIT_NO, HIT_CANCEL, HIT_OK, HIT_RA_ALL=0xB0, HIT_RA_MET, HIT_RA_REMAINING, HIT_RA_SCROLL, HIT_RA_LIST };
typedef enum { CTR_RA_ALL, CTR_RA_MET, CTR_RA_REMAINING } CtrRaFilter;
enum { OPT_POPUP_RA=1, DPAD_LEFT=1, L_BUTTON=2, DPAD_RIGHT=4, R_BUTTON=8,
       A_BUTTON=16, B_BUTTON=32, SELECT_BUTTON=64, DPAD_UP=128, DPAD_DOWN=256 };
#define FALSE 0
#define TRUE 1
static int sSlate, sCancelGrey, sEmerald, sCreamPlate, sSmall, sOptPopup=OPT_POPUP_RA, sForceRedraw;
static size_t sRaOffset, sRaTotal=197;
static CtrRaFilter sRaFilter;
static bool sRaBrowsing=true;
static int account, session, vault, retry, close_popup, count, last_end;
static const char *action="SIGN OUT", *vault_action="SAVE";
static bool can_session, warning=true;
static size_t all_rows=197, filtered_rows=197;
enum { PLATE_STATE_NORMAL, STYLE_INK, STYLE_WHITE, STYLE_GRAY, STYLE_RED };
static struct { int fg; } sStyle[5];
static void bounds(int x,int y,int w,int h){
    assert(x>=POP_X && y>=POP_Y && w>0 && h>0 && x+w<=POP_X+POP_W && y+h<=POP_Y+POP_H);
}
static void Plate(int x,int y,int w,int h,int color,int state){(void)color;(void)state;bounds(x,y,w,h);}
static void FillRect(int x,int y,int w,int h,int color){(void)color;bounds(x,y,w,h);}
static void AddHit(int x,int y,int w,int h,int id){(void)id;bounds(x,y,w,h);}
static const u8 *Ascii(const char *s){return (const u8*)s;}
static const int *FitFont(const int *font,const u8 *str,int w){(void)str;assert(w>0);return font;}
static void TextIn(const u8 *text,int x,int y,int w,int h,const int *font,int align,int color,int padding){
    (void)text;(void)font;(void)align;(void)color;(void)padding;bounds(x,y,w,h);
}
static size_t CtrRaDevice_Rows(size_t offset,CtrRaRow *rows,size_t count){
    (void)offset;(void)rows;(void)count;return all_rows;
}
static size_t CtrRaDevice_FilteredRows(CtrRaFilter filter,size_t offset,CtrRaRow *rows,size_t count){
    (void)filter;
    for(size_t i=0;i<count && offset+i<filtered_rows;++i) {
        strcpy(rows[i].title,"Example achievement");strcpy(rows[i].progress,"Preview met");rows[i].met=true;
    }
    return filtered_rows;
}
static bool CtrRaDevice_ClientWarning(void){return warning;}
static const char *CtrRaDevice_Status(void){return "Preview only - no points earned";}
static const char *CtrRaDevice_Compatibility(void){return "SAVE HISTORY UNKNOWN";}

static int hits[4];
static const char *labels[4];
static const char *CtrRaDevice_Action(void){return action;}
static bool CtrRaDevice_CanSessionLogin(void){return can_session;}
#ifdef CTR_RA_VAULT
static const char *CtrRaDevice_VaultAction(void){return vault_action;}
static void CtrRaDevice_Vault(void){++vault;}
#endif
static void CtrRaDevice_Account(void){++account;}
static void CtrRaDevice_SessionLogin(void){++session;}
static void CtrRaDevice_Retry(void){++retry;}
static void ClosePopup(void){++close_popup;}
static void PopupButton(int x,int w,int col,const char *label,int hit,int marked,const ViewState *s)
{
    (void)col; (void)marked; (void)s;
    assert(count < 4 && x >= POP_X+6 && x+w <= POP_X+POP_W-6);
    assert(!count || x >= last_end+6);
    assert(strlen(label)*6+6 <= (size_t)w);
    for(int i=0;i<count;++i)assert(hits[i]!=hit);
    last_end=x+w; hits[count]=hit; labels[count++]=label;
}
'''
fixture += helpers + layout + draw + page + "\nstatic void ActivateOption(int id) {\n" + activate + "\n}\n"
fixture += "static void PopupKeys(u16 down) {\n" + keys + "\n}\n"
fixture += r'''
static void check(const ViewState *s, size_t total)
{
    count=last_end=0;
    DrawRaPopupButtons(s,total);
    assert(hits[0]==HIT_YES && hits[1]==HIT_NO);
    assert(!strcmp(labels[1],total?"NEXT":can_session?"SIGN IN":"RETRY"));
#ifdef CTR_RA_VAULT
    assert(count==4 && hits[2]==HIT_CANCEL && hits[3]==HIT_OK);
    assert(!strcmp(labels[2],!strcmp(vault_action,"SAVE")?"SAVE TOKEN":vault_action));
#else
    assert(count==3 && hits[2]==HIT_OK);
#endif
}
int main(void)
{
    ViewState s={0};
    check(&s,197);
    count=last_end=0;DrawRaPopup(&s);assert(sRaBrowsing && sRaTotal==197);
    sRaOffset=193;count=last_end=0;DrawRaPopup(&s);assert(sRaOffset==193);
    filtered_rows=0;count=last_end=0;DrawRaPopup(&s);assert(sRaBrowsing && !sRaTotal && !sRaOffset);
    all_rows=0;count=last_end=0;DrawRaPopup(&s);assert(!sRaBrowsing);
    all_rows=filtered_rows=sRaTotal=197;sRaBrowsing=true;
    action="SIGN IN";can_session=false;check(&s,0);
    action="UNLOCK";can_session=true;vault_action="FORGET";check(&s,0);
    action="WAIT";vault_action="WAIT";check(&s,0);
    PopupKeys(A_BUTTON);assert(account==1 && sRaOffset==0);
    PopupKeys(SELECT_BUTTON);
#ifdef CTR_RA_VAULT
    assert(vault==1);
    ActivateOption(HIT_CANCEL);assert(vault==2);
#else
    assert(vault==0);
#endif
    assert(RA_ROWS >= 4);
    PopupKeys(DPAD_RIGHT);assert(sRaOffset==RA_ROWS);
    PopupKeys(DPAD_LEFT);assert(sRaOffset==0);
    PopupKeys(DPAD_DOWN);assert(sRaOffset==1);
    PopupKeys(DPAD_UP);assert(sRaOffset==0);
    RaScrollTo(RA_LIST_Y+RA_LIST_H-1);assert(sRaOffset==197-RA_ROWS);
    PopupKeys(DPAD_DOWN);assert(sRaOffset==197-RA_ROWS);
    RaScrollTo(RA_LIST_Y-1);assert(sRaOffset==0);
    ActivateOption(HIT_RA_MET);assert(sRaFilter==CTR_RA_MET && sRaOffset==0);
    sRaTotal=0;PopupKeys(DPAD_DOWN);assert(sRaOffset==0 && retry==0);
    ActivateOption(HIT_RA_REMAINING);assert(sRaFilter==CTR_RA_REMAINING);
    sRaTotal=197;
    ActivateOption(HIT_NO);assert(session==1);
    can_session=false;ActivateOption(HIT_NO);assert(sRaOffset==RA_ROWS);
    sRaBrowsing=false;ActivateOption(HIT_NO);assert(retry==1);
    PopupKeys(B_BUTTON);assert(close_popup==1);
    return 0;
}
'''
with tempfile.TemporaryDirectory(prefix="ra-popup-") as d:
    root = Path(d)
    code = root / "popup.c"
    code.write_text(fixture)
    for vault in (False, True):
        exe = root / ("vault" if vault else "no-vault")
        flags = ["-DCTR_RA_VAULT=1"] if vault else []
        subprocess.run(["cc", "-std=c99", "-Wall", "-Wextra", "-Werror",
                        *flags, str(code), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True)
subprocess.run([sys.executable, str(ROOT / "3ds_port/tests/ra_list_filter_test.py")], check=True)
print("RA popup: system row limit; three/four distinct fitting buttons; touch, SELECT, scroll bounds, direct jumps, filters, paging and close routes passed")
