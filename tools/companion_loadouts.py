"""Ordered, self-contained instrument profiles. Local persistence; no MIDI on import."""
from copy import deepcopy
from collections import Counter
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import uuid
import library
import companion_bank as bank
from companion_shelf import text
import companion_transfer as transfer

FORMAT = 'FMER-LOADOUT'
CAPACITY = 12
ROOT = Path(__file__).resolve().parents[1]

def sound(entry, title=None, notes=''):
    return dict(entry=deepcopy(entry), title=title or entry['name'], notes=notes)

def validate_sound(value):
    if not isinstance(value,dict) or set(value)!={'entry','title','notes'}:raise ValueError('Incomplete loadout instrument')
    bank.BankLibrary.validate_entry(value['entry'])
    text(value['title'],80,'Instrument title');text(value['notes'],1000,'Instrument notes',True)

def validate(profile):
    if not isinstance(profile,dict) or set(profile)!={'id','title','description','slots'}:raise ValueError('Incomplete loadout profile')
    text(profile['id'],80,'Profile identity');text(profile['title'],80,'Profile title')
    text(profile['description'],1000,'Profile description',True)
    if not isinstance(profile['slots'],list) or len(profile['slots'])!=64:raise ValueError('A loadout contains exactly 64 instruments; fill every slot')
    for value in profile['slots']:validate_sound(value)
    return profile

def seal(profile):
    validate(profile)
    return dict(format=FORMAT,version=1,payload=deepcopy(profile),sha256=hashlib.sha256(library.canonical(profile)).hexdigest())

def unpack(value):
    if not isinstance(value,dict) or set(value)!={'format','version','payload','sha256'} or value['format']!=FORMAT or type(value['version']) is not int or value['version']!=1:raise ValueError('Choose an FMER loadout profile file')
    if hashlib.sha256(library.canonical(value['payload'])).hexdigest()!=value['sha256']:raise ValueError('Loadout checksum mismatch')
    return deepcopy(validate(value['payload']))

def deployment(request):
    library.fields(request,{'profile','bank','confirmation'},'loadout deployment')
    profile=unpack(request.get('profile'))
    destination=request.get('bank');library.choice(destination,{'default','user','both'},'loadout destination')
    starts=[64] if destination=='default' else [0] if destination=='user' else [64,0]
    rows=[dict(kind='instrument',slot=start+i,entry=deepcopy(s['entry'])) for start in starts for i,s in enumerate(profile['slots'])]
    plan=transfer.plan(rows)
    return dict(profile=profile,rows=rows,plan=plan)

def bank_assignment(request):
    """Two independent 64-sound blocks; None means preserve that bank."""
    library.fields(request,{'default','user','confirmation'},'bank assignments')
    rows=[];titles=[]
    for name in ('default','user'):
        if request.get(name) is not None:
            checked=deployment(dict(profile=request[name],bank=name))
            rows.extend(checked['rows']);titles.append(('Bank A' if name=='default' else 'Bank B')+': '+checked['profile']['title'])
    if not rows:raise ValueError('Choose a profile for at least one bank')
    return dict(title='; '.join(titles),rows=rows,plan=transfer.plan(rows))

@lru_cache(maxsize=512)
def _sound_details(encoded):
    """Bounded immutable decoding cache for repeated local pairing previews."""
    state=bank.native.canonical_sound(bank.decode_record(encoded))
    state['source_generation']=0
    state['preset_id']=bank.native.CUSTOM_PRESET
    state['vced'][145:]=[32]*10
    return hashlib.sha256(bank.native.encode(state)).hexdigest(),state['controls'][160]

def sound_fingerprint(value):
    """Compare sound parameters, not labels, favorites or transient generation."""
    return _sound_details(value['entry']['native'])[0]

def pair_banks(request, included_profiles, candidates):
    """Make a reviewable proposal; never modify a saved or submitted snapshot.

    Balanced yields to a specialist in either bank. Other included combinations
    adjust Bank B. Exact custom snapshots, same-profile pairs and Classic stay
    as chosen. Exhausted specialist capacity is reported rather than silently
    substituting unrelated sounds.
    """
    library.fields(request,{'default','user','avoid_duplicates'},'bank pairing')
    enabled=request.get('avoid_duplicates',False)
    library.boolean(enabled,'avoid duplicates')
    profiles={k:unpack(request[k]) if request.get(k) is not None else None for k in ('default','user')}
    original=deepcopy(profiles)
    def overlaps():
        if not all(profiles.values()):return []
        left={sound_fingerprint(s) for s in profiles['default']['slots']}
        return [dict(slot=i,name=s['entry']['name']) for i,s in enumerate(profiles['user']['slots']) if sound_fingerprint(s) in left]
    before=overlaps();replacements=[];reason=''
    known={p['id']:p for p in included_profiles if p['id'] in ('A','B','C','D','E')}
    eligible=all(p is not None and p['id'] in known and p==known[p['id']] for p in profiles.values())
    if enabled and before:
        if not eligible:reason='Custom and Classic profiles keep their exact instruments and order. Edit a saved copy to remove overlaps.'
        elif profiles['default']['id']==profiles['user']['id']:reason='The same profile was selected twice; both exact copies are retained.'
        else:
            target='default' if profiles['default']['id']=='A' else 'user'
            other='user' if target=='default' else 'default'
            profile=profiles[target];blocked={sound_fingerprint(s) for s in profiles[other]['slots']}
            used=blocked|{sound_fingerprint(s) for s in profile['slots']}
            allowed={
                'A':set(bank.CATEGORIES),
                'B':{'Percussion'},
                'C':{'Bass','Leads','Arp','Brass','Winds','Organ'},
                'D':{'Pads','Strings','Motion','Winds','Organ'},
                'E':{'Keys','Plucks','Mallets','Bells','Leads','Arp','Motion','Winds','Organ'},
            }[profile['id']]
            pool=[(s,sound_fingerprint(s)) for s in candidates if s['entry']['category'] in allowed]
            for slot,old in enumerate(profile['slots']):
                if sound_fingerprint(old) not in blocked:continue
                choices=[(s,key) for s,key in pool if key not in used]
                if not choices:continue
                # Keep the musical category when possible. If a specialist
                # exhausts that family, Balanced fills its underrepresented
                # categories rather than consuming the start of the bass list.
                old_engine=_sound_details(old['entry']['native'])[1]
                counts=Counter(s['entry']['category'] for s in profile['slots'])
                choices.sort(key=lambda item:(item[0]['entry']['category']!=old['entry']['category'],counts[item[0]['entry']['category']] if profile['id']=='A' else 0,_sound_details(item[0]['entry']['native'])[1]!=old_engine))
                replacement,key=choices[0];profile['slots'][slot]=deepcopy(replacement);used.add(key)
                replacements.append(dict(bank=target,slot=slot,from_name=old['entry']['name'],to_name=replacement['entry']['name']))
            if replacements:
                identity=hashlib.sha256(library.canonical(profile['slots'])).hexdigest()[:16]
                profile['id']='paired-'+identity
                profile['title']=(profile['title']+' - paired')[:80]
                profile['description']=('Complementary snapshot of '+original[target]['title']+' paired with '+original[other]['title']+'. Replaced '+str(len(replacements))+' overlapping slots; original profiles are unchanged.')[:1000]
    after=overlaps()
    if enabled and after and not reason:reason='Some shared sounds remain because there are no unused instruments in the selected musical families.'
    result=dict(format='FMER-BANK-PAIR',version=1,avoid_duplicates=enabled,
                source_profiles={k:seal(p) if p else None for k,p in original.items()},
                banks={k:seal(p) if p else None for k,p in profiles.items()},
                shared_before=before,shared_after=after,replacements=replacements,reason=reason,
                exact_custom_profiles_preserved=True,hardware_access=False)
    result['sha256']=hashlib.sha256(library.canonical(result)).hexdigest()
    return result

def included(defaults):
    value=json.loads((ROOT/'host/loadout_profiles.json').read_text(encoding='utf8'))
    if value.get('format')!='FMER-INCLUDED-LOADOUTS' or value.get('version')!=1:raise ValueError('Unsupported included loadouts')
    sounds=value['sounds']
    for item in sounds.values():validate_sound(item)
    profiles=[dict(id=p['id'],title=p['title'],description=p['description'],slots=[deepcopy(sounds[i]) for i in p['sound_ids']]) for p in value['profiles']]
    defaults=json.loads((ROOT/'host/classic_loadout.json').read_text(encoding='utf8'))
    profiles.append(dict(id='classic',title='FMER Classic',description='The 64 legacy instruments from firmware734. GPL-3.0-only.',slots=[sound(e,notes='Original FMER default; GPL-3.0-only.') for e in defaults]))
    for p in profiles:validate(p)
    return profiles,list(sounds.values())

class Profiles(library.PatchLibrary):
    def __init__(self,root,executable,defaults):
        super().__init__(root,executable)
        self.included,self.sounds=included(defaults)

    def _empty(self):return dict(format='FMER-LOADOUTS',version=1,capacity=CAPACITY,revision=0,slots=[],undo_slots=None)

    def _validate_state(self,state):
        if not isinstance(state,dict) or set(state)!=set(self._empty()) or state['format']!='FMER-LOADOUTS' or state['version']!=1 or state['capacity']!=CAPACITY:raise ValueError('Unsupported profile library')
        library.integer(state['revision'],0,2**53-1,'revision')
        for field in ('slots','undo_slots'):
            items=state[field]
            if items is None and field=='undo_slots':continue
            if not isinstance(items,list) or len(items)>CAPACITY:raise ValueError('12 saved profiles available; export a profile before deleting it to make room')
            for p in items:
                validate(p)
                if str(uuid.UUID(p['id']))!=p['id']:raise ValueError('Invalid saved profile identity')
            if len({p['id'] for p in items})!=len(items):raise ValueError('Duplicate profile identity')

    def snapshot(self):return {**super().snapshot(),'included':deepcopy(self.included),'sounds':deepcopy(self.sounds)}

    def get(self,identifier):
        found=[p for p in self._read()['slots']+self.included if p['id']==identifier]
        if len(found)!=1:raise ValueError('Profile missing; refresh the list')
        return deepcopy(found[0])

    def dispatch(self,request):
        library.fields(request,{'action','revision','id','profile','file','title','confirmation','default','user','avoid_duplicates','save_review'},'loadout request')
        action=request.get('action')
        if action=='pair':
            result=pair_banks({k:request[k] for k in ('default','user','avoid_duplicates') if k in request},self.included,self.sounds)
            save_review=request.get('save_review',False)
            library.boolean(save_review,'save pairing review')
            if save_review:
                self.root.mkdir(parents=True,exist_ok=True)
                with self._lock():self._atomic(self.root/'last-bank-pair-review.json',library.canonical(result))
            return result
        if action=='export':return seal(self.get(request.get('id')))
        library.choice(action,{'save','copy','import','delete','undo'},'loadout action')
        def change(state):
            items=deepcopy(state['slots'])
            if action=='undo':
                if state['undo_slots'] is None:raise ValueError('Nothing to undo')
                return deepcopy(state['undo_slots'])
            if action=='delete':
                if request.get('confirmation')!='Delete profile':raise ValueError('Confirm deleting this local profile')
                if not any(p['id']==request.get('id') for p in items):raise ValueError('Saved profile missing')
                return [p for p in items if p['id']!=request['id']]
            if action=='copy':
                p=self.get(request.get('id'));p['title']=text(request.get('title'),80,'Profile title')
            elif action=='import':p=unpack(request.get('file'))
            else:p=deepcopy(validate(request.get('profile')))
            existing=next((i for i,x in enumerate(items) if x['id']==p['id']),None) if action=='save' else None
            if existing is not None:items[existing]=p
            else:
                if action=='save' and p['id']!='new':raise ValueError('Copy an included profile before editing; missing saved profiles cannot be overwritten')
                p['id']=str(uuid.uuid4());items.append(p)
            return items
        self._mutate(request.get('revision'),action,change)
        return self.snapshot()
