using System.Runtime.CompilerServices;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

namespace LockerMiniGame
{
	public class ScrewView : MonoBehaviour, IPointerEnterHandler, IEventSystemHandler, IPointerExitHandler, IPointerDownHandler
	{
		[Tooltip("0 = top-left, 1 = top-right, 2 = bottom-left, 3 = bottom-right")]
		public int index;

		public LockerGameManager game;

		[Tooltip("Screw image")]
		public Image image;

		[Tooltip("Glow ring behind the screw")]
		public Image glow;

		[CompilerGenerated]
		private Vector2 HomeLocalPosition__BackingField;

		public Vector2 HomeLocalPosition
		{
			[CompilerGenerated]
			get
			{
				return HomeLocalPosition__BackingField;
			}
			[CompilerGenerated]
			private set
			{
				HomeLocalPosition__BackingField = value;
			}
		}

		public bool Removed { get; set; }

		private void Awake()
		{
			Transform transform = base.transform;
			HomeLocalPosition = transform.localPosition;
		}

		public void OnPointerEnter(PointerEventData e)
		{
			if ((bool)game)
			{
				game.OnScrewHover(this, enter: true);
			}
		}

		public void OnPointerExit(PointerEventData e)
		{
			if ((bool)game)
			{
				game.OnScrewHover(this, enter: false);
			}
		}

		public void OnPointerDown(PointerEventData e)
		{
			if (e.button == PointerEventData.InputButton.Left && (bool)game)
			{
				game.OnScrewPressed(this, e.position);
			}
		}
	}
}
