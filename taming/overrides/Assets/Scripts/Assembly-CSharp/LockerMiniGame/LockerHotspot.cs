using System.Collections;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.EventSystems;

namespace LockerMiniGame
{
	public class LockerHotspot : MonoBehaviour, IPointerEnterHandler, IEventSystemHandler, IPointerExitHandler, IPointerClickHandler
	{
		public LockerHotspotKind kind;

		public LockerCutscene owner;

		public void OnPointerEnter(PointerEventData e)
		{
			// Reconstructed from IL: hover shown only when hot spot is active for
			// current cutscene state (Locker1 -> State.Cut1(2), Vent -> State.Cut2(3)).
			// Cpp2IL had boxed the enum subtraction into `object obj = _state - N; obj == null`.
			if (owner != null)
			{
				LockerCutscene lockerCutscene = owner;
				if (kind == LockerHotspotKind.Locker1)
				{
					bool flag = lockerCutscene._state == LockerCutscene.State.Cut1;
					LockerCutscene.SetVisible(lockerCutscene.locker1Hover, flag);
				}
				else if (kind == LockerHotspotKind.Vent)
				{
					bool flag2 = lockerCutscene._state == LockerCutscene.State.Cut2;
					LockerCutscene.SetVisible(lockerCutscene.ventHover, flag2);
				}
			}
		}

		public void OnPointerExit(PointerEventData e)
		{
			if ((bool)owner)
			{
				LockerCutscene lockerCutscene = owner;
				if (kind == LockerHotspotKind.Locker1)
				{
					LockerCutscene.SetVisible(lockerCutscene.locker1Hover, false);
				}
				else if (kind == LockerHotspotKind.Vent)
				{
					LockerCutscene.SetVisible(lockerCutscene.ventHover, false);
				}
			}
		}

		public void OnPointerClick(PointerEventData e)
		{
			// Reconstructed from LockerHotspot.OnPointerClick IL: the original
			// `owner.StartCoroutine(new LockerCutscene.<...>d__NN(0))` calls were
			// flattened by Cpp2IL into typeof(...) + a Method-not-found note on a
			// null IEnumerator. Both nested coroutine state machines and their
			// (int state) constructors exist in LockerCutscene.cs.
			if (e.button != PointerEventData.InputButton.Left || !owner)
			{
				return;
			}
			LockerCutscene lockerCutscene = owner;
			if (kind == LockerHotspotKind.Outside)
			{
				owner.Close();
				return;
			}
			if (kind == LockerHotspotKind.Vent)
			{
				if (lockerCutscene._state != LockerCutscene.State.Cut2)
				{
					return;
				}
				owner.StopAllCoroutines();
				IEnumerator routine = new LockerCutscene._003CEnterMinigameRoutine_003Ed__43(0);
				owner.StartCoroutine(routine);
			}
			else
			{
				if (lockerCutscene._state != LockerCutscene.State.Cut1)
				{
					return;
				}
				owner.StopAllCoroutines();
				IEnumerator routine2 = new LockerCutscene._003CCut1To2Routine_003Ed__42(0);
				owner.StartCoroutine(routine2);
			}
		}
	}
}
