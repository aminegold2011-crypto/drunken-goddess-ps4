# tam09 tools
- `norm_ilspy.py <ilspydecomp.cs> <out.cs>` normalizes ILSpy C# output of recovered Assembly-CSharp.dll:
  strips //IL_/ //ILSpy comments, escapes compiler-generated identifiers, maps cross-class <Prop>k__BackingField refs to Prop, fixes (T)(ref x) -> x and (Object) -> (UnityEngine.Object), adds using Object alias.
  Measured normalized ILSpy error counts vs raw388 baseline (same 388 tree/refs): TargetManager 386 (=raw), ArinRequest 420, ActionListPanel 334, MassageTutorial 403, ExpressionResolver 288, CalendarGridUI 284 (raw 290); remaining markers are NoteDecompilerIssue only (254/387/214/278/161/165 vs raw 672/873/534/639/543/476). Use whichever base (raw388 or normalized ILSpy) is easier; deliver real logic.
