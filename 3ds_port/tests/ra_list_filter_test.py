#!/usr/bin/env python3
"""Use a synthetic full-sized list to verify browsing and server warnings."""
from pathlib import Path
import subprocess
import tempfile
root = Path(__file__).resolve().parents[2]
source = (root / "3ds_port/src/3ds_ra_session.c").read_text()
start = source.index("size_t CtrRaSession_FilteredRows(")
end = source.index("const char *CtrRaSession_Notice(", start)
fixture = r'''
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "3ds_ra_ui_types.h"
typedef struct { bool available, verified; unsigned accountUnlocked; char progress[24]; } CtrRaRuleStatus;
typedef struct { unsigned id, points; const char *title; } rc_client_achievement_t;
typedef struct { unsigned num_achievements; const rc_client_achievement_t **achievements; } rc_client_achievement_bucket_t;
typedef struct { unsigned num_buckets; rc_client_achievement_bucket_t *buckets; } rc_client_achievement_list_t;
#define RC_CLIENT_ACHIEVEMENT_UNLOCKED_BOTH 3
#define CTR_RA_LOCAL_APPRENTICE_DEFEATED 1
#define CTR_RA_LOCAL_APPRENTICE_PARTNERED 2
typedef struct { int status; void *preview; unsigned accountChecks; bool clientWarning;
unsigned apprenticeOfficialUnlocked[2]; struct {unsigned seen;} apprentice; } CtrRaSession;
static rc_client_achievement_t definitions[198];
static const rc_client_achievement_t *pointers[198];
static rc_client_achievement_bucket_t bucket={198,pointers};
static rc_client_achievement_list_t list={1,&bucket};
static rc_client_achievement_list_t *CtrRaPreview_List(void *p) {(void)p;return &list;}
static void rc_client_destroy_achievement_list(rc_client_achievement_list_t *p) {(void)p;}
static bool CtrRaPreview_RuleStatus(void *p,unsigned id,CtrRaRuleStatus *v) {
    (void)p; *v=(CtrRaRuleStatus){.available=true};
    if(id==1) v->accountUnlocked=1;
    if(id==2) v->verified=true;
    return true;
}
'''
fixture += source[start:end]
fixture += r'''
int main(void) {
    CtrRaSession s={.status=CTR_RA_VIEWING,.accountChecks=3};
    for (unsigned i=0;i<198;i++) {
        definitions[i]=(rc_client_achievement_t){i+1,5,"Example"};
        pointers[i]=&definitions[i];
    }
    definitions[0]=(rc_client_achievement_t){101000001,0,"Warning: Unknown Emulator"};
    definitions[1].id=1; definitions[2].id=2;
    CtrRaRow rows[4]={0};
    assert(CtrRaSession_Rows(&s,0,rows,4)==197);
    assert(CtrRaSession_ClientWarning(&s));
    assert(rows[0].id==1 && rows[0].met && rows[0].unlocked);
    assert(rows[1].id==2 && rows[1].met && !rows[1].unlocked);
    assert(!strcmp(rows[1].progress,"Preview met"));
    assert(CtrRaSession_FilteredRows(&s,CTR_RA_MET,0,rows,4)==2);
    assert(rows[0].id==1 && rows[1].id==2);
    assert(CtrRaSession_FilteredRows(&s,CTR_RA_REMAINING,0,rows,4)==195);
    assert(!rows[0].met && rows[0].id==4);
    assert(CtrRaSession_Rows(&s,193,rows,4)==197 && rows[3].id==198);
    assert(CtrRaSession_Rows(&s,198,NULL,0)==197);
    /* Unexpected IDs are not silently stripped; likewise an ordinary set
       row with a similar title is not categorised as a server diagnostic. */
    definitions[0].title="Other diagnostic";
    assert(CtrRaSession_Rows(&s,0,rows,4)==198 && !CtrRaSession_ClientWarning(&s));
    definitions[0].title="Warning: Unknown Emulator"; definitions[0].id=200;
    assert(CtrRaSession_Rows(&s,0,rows,4)==198 && !CtrRaSession_ClientWarning(&s));
    s.status=CTR_RA_OFF;
    assert(CtrRaSession_Rows(&s,0,rows,4)==0 && !CtrRaSession_ClientWarning(&s));
    return 0;
}
'''
with tempfile.TemporaryDirectory() as d:
    p=Path(d)/"test.c"; p.write_text(fixture)
    exe=Path(d)/"test"
    subprocess.run(["cc","-std=c99","-Wall","-Wextra","-Werror","-I",str(root/"3ds_port/include"),str(p),"-o",str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
print("RA list: 197 gameplay achievements, separate server warning, filtered status, pagination and signed-out list passed")
