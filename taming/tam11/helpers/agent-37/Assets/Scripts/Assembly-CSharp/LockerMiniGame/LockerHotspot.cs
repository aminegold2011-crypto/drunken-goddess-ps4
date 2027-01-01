using UnityEngine;
using UnityEngine.EventSystems;

namespace LockerMiniGame
{
	// tam11 override (agent-37 helper). Recovered IL from Assembly-CSharp.dll
	// (SHA-256 2B28D3016B0C2FDFA91C6BE8B4D6A93BD07C0222724F1FC929C0A7995C6C3F8D):
	// OnPointerEnter RVA 0x138580, OnPointerExit 0x138680, OnPointerClick 0x138740.
	// Their decompiled bodies are inlined copies of LockerCutscene.OnHotspotHover
	// (kind, enter) and LockerCutscene.OnHotspotClick (kind): identical enum branches,
	// identical state checks and the same lost constructor note at 0x1803F2F90.
	// Calling those public methods preserves the observed behavior while removing the
	// direct accesses to LockerCutscene's non-public State / _state / SetVisible members
	// and nested iterator classes that produced CS0122 when the inlined IL was
	// decompiled back to C#.
	public class LockerHotspot : MonoBehaviour, IPointerEnterHandler, IEventSystemHandler, IPointerExitHandler, IPointerClickHandler
	{
		public LockerHotspotKind kind;

		public LockerCutscene owner;

		public void OnPointerEnter(PointerEventData e)
		{
			if (owner != null)
			{
				owner.OnHotspotHover(kind, true);
			}
		}

		public void OnPointerExit(PointerEventData e)
		{
			if (owner != null)
			{
				owner.OnHotspotHover(kind, false);
			}
		}

		public void OnPointerClick(PointerEventData e)
		{
			if (e.button == PointerEventData.InputButton.Left && owner != null)
			{
				owner.OnHotspotClick(kind);
			}
		}
	}
}
