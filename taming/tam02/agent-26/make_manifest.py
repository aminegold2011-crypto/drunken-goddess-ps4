import json, hashlib
from pathlib import Path

stats = json.load(open(r'C:\taming-work\stats.json'))
ver = json.load(open(r'C:\taming-work\verification.json'))


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


INFO = {
 'GameCalendar.cs': {
   'methods_reconstructed': ['GameCalendar.GetDaysInMonth(int)', 'GameCalendar.GetWeekdayIndex(int,int,int)'],
   'source_basis': 'New-export Assembly-CSharp.dll IL (C:\\taming-work\\il\\GameCalendar.il) + raw script. GetDaysInMonth: raw retained only the inlined array bounds check (IndexOutOfRangeException branch); restored `return DaysInMonth[month - 1];` (array literal 31,28,31,30,31,30,31,31,30,31,30,31 from raw/.cctor). GetWeekdayIndex: IL shows `day + (-366)` (ldc.i8 4294966930 = 0xFFFFFFA2), `year * 365`, add, month loop `for (i=1; i<month; i++) sum += DaysInMonth[i-1]` (lifted as unmanaged add), then lost `imul` + `>>2` + `>>31` + add + `*7` + `sub` = Roslyn signed `% 7` on the sum; restored as `num = year*365 + (day-366); ...; return num % 7;`.',
   'hypotheses': [],
   'verification_note': 'Standalone .NET console test: 1/1/1=0 (SUN), 1/1/2=1, 1/6/12=1 (MON), all 365 days of year 1 advance weekday by +1 mod 7 (bad=0), 1/12/31=0 -> 2/1/1=1.',
 },
 'LobbyMenuButton.cs': {
   'methods_reconstructed': ['LobbyMenuButton.OnButtonClick()'],
   'source_basis': 'DLL IL + raw script: four-way switch on ButtonType preserved in raw (including enum values Save=0, Load=1, Config=2, Title=3) but with corrupted `(nint)obj2 == 1` and `object obj = buttonType - 1` arithmetic; rewritten as C# switch: Save -> saveLoadWindow.Open(SaveLoadPanel.Mode.Save); Load -> Open(Load); Config -> settingMenu.SetActive(true); Title -> fadeInOut.FadeOutAndLoadScene("Scenes/StartMenu"). SaveLoadPanel.Mode Load=0/Save=1 confirmed in raw SaveLoadPanel.cs and IL.',
   'hypotheses': [],
   'verification_note': 'SetActiveTrue/SetActiveFalse/Start kept from raw (semantics unchanged).',
 },
 'ChapterTitle.cs': {
   'methods_reconstructed': ['ChapterTitle.Title(int,int,int)', 'ChapterTitle.Refresh()'],
   'source_basis': 'DLL IL + raw script. Title: raw lost load of `chapter` into local before ToString() (`int num = default;`); restored key = "ui.chapter." + chapter, suffix ".s" when smChoice==1 / ".m" when smChoice==2, append suffix only when UIText.Has(key+suffix), return lang<0 ? UIText.Get(key) : UIText.Get(key, lang). Refresh: clamp currentChapter to [1, ChapterCount=3], label = string.Format(UIText.Get("ui.chapter.label", lang), chapter) (lost il2cpp_value_box arg), chapter name with nowPlayer.smChoice, font via DataManager.instance.GetCurrentFont() (raw inlined fonts[PlayerPrefs.GetInt("Language",1)] bounds check), text = "<size=22><color=#B8AFA0>" + label + "</color></size>  <size=27><color=#FFDFA0>" + name + "</color></size>" (literal rich-text tags from raw; final setter was lost Text.set_text indirect call). Awake/OnEnable/OnDisable/Start/Group unchanged.',
   'hypotheses': ['Refresh calls static Title(chapter, smChoice, language) instead of duplicating the inlined suffix logic; semantically identical. Font lookup uses GetCurrentFont() (identical bounds behavior for valid language indices).'],
   'verification_note': 'DataManager.fonts private->internal also removes the two CS0122 errors that ChapterTitle raw had at lines 166/168.',
 },
 'DataManager.cs': {
   'methods_reconstructed': ['DataManager.get_IsDemo()', 'DataManager.add/remove_OnLanguageChanged', 'DataManager.NotifyLanguageChanged()', 'DataManager.GetFont(int)', 'DataManager.GetCurrentFont()', 'DataManager.Awake()', 'DataManager.SaveData()', 'DataManager.AutoSave()', 'DataManager.LoadData()', 'DataManager.PeekSlot(int)', 'DataManager.AdvanceGameDate()', 'DataManager.ScheduleNextArinVisit(int)', 'DataManager.StartNewGame()', 'DataManager..ctor()'],
   'source_basis': 'DLL IL + raw script. IsDemo: DemoBuild(true) short-circuit then instance/nowPlayer null-safe check. Event: raw lifted accessor loop (Delegate.Combine/Remove + Method not found @1803320F0) is a corrupted compiler-generated field-like event; DLL metadata declares `.event Action OnLanguageChanged` with private static backing field OnLanguageChanged and add/remove accessors -> restored `public static event Action OnLanguageChanged;` and `OnLanguageChanged?.Invoke();`. GetFont bounds check; GetCurrentFont = GetFont(PlayerPrefs.GetInt("Language",1)). Awake singleton/dontdestroy/path = Application.persistentDataPath + "/". SaveData/AutoSave: lastSaveTime = DateTime.Now.ToString("yyyy-MM-ddTHH:mm:ss"), JsonUtility.ToJson(nowPlayer), File.WriteAllText(path + nowSlot.ToString()) (native `this+56` field load = nowSlot; instance layout fonts@32, nowPlayer@40, path@48, nowSlot@56). LoadData/PeekSlot slot file path + JsonUtility.FromJson<PlayerData>. AdvanceGameDate: resets receptionPlayedToday/receptionOrgasmCountToday/receptionReputationDecreased/receptionFemaleRatioDecreased/receptionRoute1Failed/lobbyCustomersRolled/arinMassageLate/arinChatCountToday/aloneDayNoticeShown, decrements receptionRageDaysLeft if >0, resets shopState to 0 if !=0, increments day with DaysInMonth rollover (month 12 -> 1 + year++), daysSinceArinArrived++, XwitterFeed.OnNewDay(nowPlayer), HStatus.OnNewDay(nowPlayer). ScheduleNextArinVisit: loops daysLater days advancing day/month (no year rollover) and calls XwitterFeed.OnVisitScheduled(nowPlayer, daysLater). StartNewGame: nowPlayer = new PlayerData(); nowSlot = -1. `fonts` widened private->internal (raw ChapterTitle / CharacterInteractionMenu / DialogueTrigger access instance.fonts directly); field-like initializer nowPlayer = new PlayerData() preserves ctor IL (raw base._002Ector() artifact removed, same fix as owner newpass7).',
   'hypotheses': ['AdvanceGameDate tail: last lifted instruction at native offset 423 is lost (`Invalid instruction: 423 Invalid "Jump target not found in method: 0x1803F2320"`, raw replaces with throw NullReferenceException). Implemented as trailing `AutoSave();` (medium-high confidence: method is void, AutoSave is the only save-tail in this class and DateSkipController calls AdvanceGameDate per skipped day and AutoSave once at the end of the skip).', 'PeekSlot(int slot): raw lost the slot load (`int num = default;`); restored path + slot.ToString() from the method parameter.'],
   'verification_note': 'Error categories fixed: CS0019/CS0023/CS0030/CS0117/CS0122/CS0266/CS1061. Also removes 66 CS0122 errors in 12 other files via fonts/_shopState accessibility.',
 },
 'PlayerData.cs': {
   'methods_reconstructed': ['PlayerData..ctor() (no code change except artifact removal)', 'PlayerData.get_shopState()/set_shopState(int) (verified vs IL)'],
   'source_basis': 'Owner newpass7 PlayerData.cs (raw minus `list._002Ector()` artifact) + new-export DLL IL. Verified `.ctor` IL assigns 54 fields via stfld and class has 17 initialized fields = raw file complete (all 172 fields match DLL). Removed trailing `Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90")` (same generic List<T>..ctor ctor-call artifact as `@1803F2F90` seen in ArinBlinkController BlinkLoop ctor; no real call lost), removed Cpp2IL using + //IL_ comments. `_shopState` widened private->internal (directly accessed from 7 other scripts: CharacterInteractionMenu, ConfirmWindowManager, CustomerManager, DataManager, MapManager, ArinLobbyFlow, ShopStateVisibility); [SerializeField] kept. Setter IL verified: if (_shopState != value) _shopState = value.',
   'hypotheses': [],
   'verification_note': 'shopState property + all field defaults untouched vs newpass7/raw.',
 },
 'ArinController.cs': {
   'methods_reconstructed': ['ArinController.Start()', 'ArinController.ResetSpecialEffects()', 'ArinController.GetEyebrowSprite/GetEyeSprite/GetMouthSprite(int)', 'ArinController.Pick(Sprite[],int)', 'ArinController.SetExpression(int,int,int)', 'ArinController.SetExpression(int,int,int,bool,bool)', 'ArinController.SetHappy/SetSad/SetAngry/SetShy()', 'ArinController.SetClothes()'],
   'source_basis': 'DLL IL + raw script. Start = ResetSpecialEffects() + SetClothes() (raw Start inlined SetClothes body). ResetSpecialEffects deactivates blushingImage/contemptImage gameObjects when non-null. Get*Sprite / Pick: null + 0 < number <= sprites.Length bounds then sprites[number-1] (raw retained array check with IndexOutOfRangeException artifact). SetExpression(3 args) delegates with (false,false). SetExpression(5 args): ResetSpecialEffects(); for each of eyebrow/eye/mouth if index>0 && index<=sprites.Length && image!=null assign sprites[index-1]; blushingImage.gameObject.SetActive(isBlushing) and contemptImage.gameObject.SetActive(isContempt) when non-null (IL locals 31/32 = bool args; ArinFaceScript.Apply tokens "blush"/"contempt" confirm mapping). SetHappy/SetSad/SetAngry/SetShy integer indices straight from IL: (1,2,5), (3,4,2), (4,1,8), (2,6,3). SetClothes: exact seasonal mapping from raw: month 12/1/2 -> index 4; month-3<=2 (3-5) -> 1; month-6<=2 (6-8) -> 2; month-9<=2 (9-11) -> 3; else 1; if index <= clothesSprites.Length && clothesImage != null assign clothesSprites[index-1].',
   'hypotheses': ['SetHappy/SetSad/SetAngry/SetShy bool args were lost by Cpp2IL (`ldloc 1; ldloc 2` locals never stored; no in-game callers found in recovered scripts). Implemented SetHappy(1,2,5,false,false), SetSad(3,4,2,false,false), SetAngry(4,1,8,false,true), SetShy(2,6,3,true,false) based on expression names; only SetExpression(5 args) is called at runtime by ArinFaceScript/ArinStandingLook with parsed flags.'],
   'verification_note': 'All 11 raw errors (CS0019 x2, CS0266 x9 from Cpp2IL `object` index arithmetic) removed; public API unchanged (11 fields/14 methods identical to DLL).',
 },
 'ArinBlinkController.cs': {
   'methods_reconstructed': ['ArinBlinkController.OnEnable()', 'ArinBlinkController.SetSeasonalClothes()', 'ArinBlinkController.OnDisable()', 'ArinBlinkController.StartBlinking()', 'ArinBlinkController.StopBlinking()', 'ArinBlinkController.BlinkLoop()', 'ArinBlinkController.SetEyeState(bool)'],
   'source_basis': 'DLL IL + raw script. Raw compile errors CS0122 x2: outer class accessed private fields of nested compiler-generated `<BlinkLoop>d__16` state machine; rewrite uses native C# iterator method BlinkLoop() so Roslyn emits a valid state machine (raw state-machine ctor `((IDisposable)this).Dispose()` artifact dropped). OnDisable/StartBlinking/StopBlinking/SetEyeState lifted faithfully: cancel existing blinkCoroutine; SetEyeState(true); StartCoroutine(BlinkLoop()); SetEyeState toggles arinEyeOn.SetActive(eyeOpen) / arinEyeOff.SetActive(!eyeOpen) null-guarded. Serialized fields/headers/defaults preserved exactly (Lobby.unity lines 85671-85677 serialize arinClothes, spring/summer/autumn/winterClothes, blinkInterval=4, blinkDuration=0.1; arinEyeOn/arinEyeOff/arinBase).',
   'hypotheses': ['OnEnable (native 0x1803EE61C..): lifted IL stops after `arinClothes == null` check with four missing jump targets; implemented as SetSeasonalClothes(); StartBlinking(); — same 82-byte lifted size as SetSeasonalClothes suggests inlining/guard. OnDisable and StartBlinking bodies are intact in IL.', 'SetSeasonalClothes season->sprite mapping not recoverable from IL (jump targets 0x1803EE8AC/8B7/897 missing): inferred from ArinController.SetClothes in the same Lobby scene: months 3-5 springClothes, 6-8 summerClothes, 9-11 autumnClothes, 12/1/2 winterClothes, null-guard arinClothes first (guard is from IL).', 'BlinkLoop body lost (`Unmanaged memory load ... Indirect jump`, MoveNext state check `<= 5` remnant): reconstructed as infinite loop wait blinkInterval -> SetEyeState(false) -> wait blinkDuration -> SetEyeState(true). Interval/duration values exist in scene serialization; exact yield count unverifiable without native binary.'],
   'verification_note': 'No in-game callers of ArinBlinkController found in recovered scripts; ProfileArinLook only calls GetComponent<ArinBlinkControllerSC>().enabled=false.',
 },
 'ArinBlinkControllerSC.cs': {
   'methods_reconstructed': ['ArinBlinkControllerSC.OnEnable()', 'ArinBlinkControllerSC.OnDisable()', 'ArinBlinkControllerSC.StartBlinking()', 'ArinBlinkControllerSC.StopBlinking()', 'ArinBlinkControllerSC.BlinkLoop()', 'ArinBlinkControllerSC.SetEyeState(bool)'],
   'source_basis': 'DLL IL + raw script. Raw compile errors CS0122 x3: private state-machine fields accessed from outer class -> C# iterator rewrite. OnEnable body fully present in raw (cancels existing coroutine, SetEyeState(true), StartCoroutine(BlinkLoop()) — identical to StartBlinking) => OnEnable calls StartBlinking(). OnDisable/StartBlinking/StopBlinking/SetEyeState identical pattern to ArinBlinkController (IL-verified). Serialized fields preserved: arinEyeOn, arinEyeOff, blinkInterval=4f, blinkDuration=0.1f (Lobby.unity lines 53660-53661, 56778-56779, 68931-68932, 70520-70521).',
   'hypotheses': ['BlinkLoop body lost in nested `<BlinkLoop>d__9`.MoveNext (same lifted pattern as d__16, `<= 5` switch remnant, 6442450944L unmanaged-load artifact): reconstructed interval->eye closed->duration->eye open loop; medium confidence, exact yield sequence unverifiable without native binary.'],
   'verification_note': 'ProfileArinLook.cs (WRMY/Lobby/ProfileArinLook.cs:277) uses GetComponent<ArinBlinkControllerSC>() and only disables it; public StartBlinking/StopBlinking surface preserved.',
 },
}

files = []
for s in stats:
    f = s['file']
    info = INFO[f]
    files.append({
        'path': 'Assets/Scripts/Assembly-CSharp/' + f,
        'override_path_in_slice': 'taming/overrides/Assets/Scripts/Assembly-CSharp/' + f,
        'action': 'replace',
        'override_bytes': s['override_bytes'],
        'override_sha256': s['override_sha256'],
        'raw_export_bytes': s['raw_bytes'],
        'raw_export_sha256': s['raw_sha256'],
        'errors_before': s['errors_before'],
        'error_codes_before': s['error_codes_before'],
        'errors_after': s['errors_after'],
        'markers_in_raw': s['raw_markers'],
        'markers_in_override': s['override_markers'],
        'methods_reconstructed': info['methods_reconstructed'],
        'source_basis': info['source_basis'],
        'hypotheses': info['hypotheses'],
        'verification_note': info['verification_note'],
        'compile': '0 errors / 0 warnings in file (full-tree Roslyn compile with Unity 6000.0.85f1 refs)',
    })

manifest = {
 'schema': 'tam02-slice-manifest-v1',
 'task': 'tam02',
 'agent': 'agent-26',
 'agent_number': 26,
 'role': 'helper',
 'helper_branch': 'agent-26/help-tam02',
 'slice': '8 top-level Assembly-CSharp scripts: GameCalendar, LobbyMenuButton, ChapterTitle, DataManager, PlayerData, ArinController, ArinBlinkController, ArinBlinkControllerSC',
 'baseline': {
   'description': 'NEW IL-recovery export (Cpp2IL 1.0.11 + ILSpy 11.3) from GitHub Actions run 52768422933; supersedes old run 52746669712 / Cpp2IL 1.0.9 output',
   'run_id': 52768422933,
   'artifacts': {'taming-unity-export': 18249570915, 'taming-scripts': 18248389564},
   'downloaded_artifact_zips': {
      'new-export.zip': {'bytes': 271248264, 'sha256': sha(r'C:\taming\new-export.zip')},
      'new-scripts.zip': {'bytes': 3028375, 'sha256': sha(r'C:\taming\new-scripts.zip')},
   },
   'inner_export_zip': {'path': 'C:\\taming\\new-export\\taming-unity-export.zip', 'bytes': 268010617, 'sha256': sha(r'C:\taming\new-export\taming-unity-export.zip')},
   'game_assemblies': {
      'Assembly-CSharp.dll': {'bytes': 3724800, 'sha256': sha(r'C:\taming\unity-export\taming\AuxiliaryFiles\GameAssemblies\Assembly-CSharp.dll')},
      'Assembly-CSharp-firstpass.dll': {'bytes': 82944, 'sha256': sha(r'C:\taming\unity-export\taming\AuxiliaryFiles\GameAssemblies\Assembly-CSharp-firstpass.dll')},
   },
   'scripts_count': 388,
   'note': 'Owner newpass7 (agent-59) already had the 8-slice baseline as raw except PlayerData.cs (minus list._002Ector), DataManager.cs (minus base._002Ector), ArinBlinkController/SC (partial state-machine fixes). Overrides were authored from raw export + DLL IL and verified on the raw baseline tree.',
 },
 'harness': ver['tool'] + ' | ' + ver['csc_flags'],
 'references': ver['refs'],
 'baseline_compile': {'files': ver['baseline_json']['files'], 'errors': ver['baseline_json']['errors'], 'error_files': ver['baseline_json']['error_files'], 'zero_error_files': ver['baseline_json']['zero_error_files'], 'by_code': ver['baseline_json']['by_code'], 'baseline_tree': ver['baseline_tree']},
 'files': files,
 'cross_file_effects': {
   'removed_cs0122_errors_via_accessibility': {
     'symbols': ['DataManager.fonts private->internal (also removes ChapterTitle raw CS0122 x2, superseded by override)', 'PlayerData._shopState private->internal (also removes DataManager raw CS0122 x2, superseded by override)'],
     'other_files': [{'file': c['file'], 'before': c['before'], 'after': c['after'], 'removed': c['removed_codes']} for c in ver['files_with_changed_error_counts'] if c['file'] not in [s['file'] for s in stats]],
     'total_cs0122_removed_in_other_files': sum(c.get('CS0122', 0) for c in (x['removed_codes'] for x in ver['files_with_changed_error_counts'] if x['file'] not in [s['file'] for s in stats])),
     'new_errors_added_in_other_files': 0,
   },
   'other_files_delta': 'error counts decreased in 26 files total (8 slice files + 18 other files); 0 diagnostics added anywhere (new_diagnostics_not_in_baseline=0, see verification.json)',
   'zero_error_files_gained_beyond_slice': ['WRMY/Lobby/ShopStateVisibility.cs'],
 },
 'verification': {
   'command': 'python C:\\taming-work\\tools\\compile.py --src-dir C:\\taming-work\\verify\\Assets\\Scripts\\Assembly-CSharp --out C:\\taming-work\\verify-result.json --errors-txt C:\\taming-work\\verify-errors.txt --spine-aliases',
   'verify_tree': 'rawfix tree (= raw new-export scripts + FertilityCycle parse fix + Spine alias qualification, identical to base.json run) with the 8 override files copied over Assets/Scripts/Assembly-CSharp/',
   'totals': {'before_errors': ver['baseline_json']['errors'], 'after_errors': ver['with_agent26_overrides']['errors'], 'delta_errors': ver['delta']['errors'], 'before_error_files': ver['baseline_json']['error_files'], 'after_error_files': ver['with_agent26_overrides']['error_files'], 'before_zero_error_files': ver['baseline_json']['zero_error_files'], 'after_zero_error_files': ver['with_agent26_overrides']['zero_error_files'], 'slice_errors_before': ver['slice_before'], 'slice_errors_after': ver['slice_after'], 'new_diagnostics_not_in_baseline': ver['new_diagnostics_not_in_baseline']},
   'api_surface': ver['api_surface_compare']['result'],
   'gamecalendar_console_test': ver['gamecalendar_console_test'],
   'evidence_dir': 'taming/tam02/agent-26',
   'evidence_files': ['verification.json', 'api-compare.json', 'compile.py', 'stats.py', 'compare.py', 'compare_api.py', 'make_evidence.py', 'make_manifest.py', 'apicheck_build.py', 'apicheck-stubs.cs', 'summary.txt'],
 },
 'unresolved_and_hypotheses': [
   'No native GameAssembly / UnityFramework binary or decryption key is available to the fleet (only run artifacts taming-unity-export + taming-scripts); Cpp2IL-lifted IL for indirect jumps / unmanaged loads is irrecoverably corrupt for: ArinBlinkController.OnEnable & SetSeasonalClothes (jump targets 0x1803EE61C/6C6/603/8AC/8B7/897), ArinBlinkController/SC.BlinkLoop MoveNext (indirect jump table), DataManager.AdvanceGameDate final call at native offset 423.',
   'Items delivered as labeled hypotheses (not observable in artifacts): AdvanceGameDate trailing AutoSave(); SetHappy/SetSad/SetAngry/SetShy blushing/contempt bool args; blink loop yield body; seasonal sprite mapping in ArinBlinkController.SetSeasonalClothes (inferred from ArinController.SetClothes + Lobby scene fields).',
   'All 8 files compile with 0 errors / 0 warnings in full-tree Roslyn context; all public/internal/serialized fields preserved (172 fields in PlayerData, 9 in DataManager, etc.); API surface diff vs original DLL: 0 missing, 0 extra.',
 ],
}
out = Path(r'C:\taming-work\MANIFEST.agent-26.json')
out.write_text(json.dumps(manifest, indent=1), encoding='utf-8')
print('manifest bytes', out.stat().st_size)
