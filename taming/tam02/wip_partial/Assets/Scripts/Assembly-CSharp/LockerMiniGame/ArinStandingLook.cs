using System;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.UI;

namespace LockerMiniGame
{
	public class ArinStandingLook : MonoBehaviour
	{
		public ArinController expressions;

		[Header("Layers")]
		public Image body;

		public Image bodyTied;

		public Image clothes;

		public Image gown;

		public Image hair;

		public Image mask;

		public Image hat;

		public Image sunglasses;

		[Tooltip("Second contempt overlay (Contempt2). Found by name under this object when empty.")]
		public Image contempt2;

		[Tooltip("Question mark beside the head (Question). Found by name under this object when empty.")]
		public Image question;

		[Tooltip("Outfit sprites 1-4 (spring, summer, autumn, winter)")]
		public Sprite[] outfits = new Sprite[4];

		[Tooltip("Outfit number (1-4) that comes with the sunglasses")]
		public int sunglassesOutfit = 2;

		[Header("Default face")]
		public int defaultEyebrow = 1;

		public int defaultEye = 1;

		public int defaultMouth = 1;

		public bool IsGown { get; private set; }

		public static int SeasonOutfit()
		{
			//IL_0200: Expected I4, but got Obj
			//IL_014e: Expected Obj, but got I4
			//IL_016e: Unknown result type (might be due to invalid IL or missing references)
			//IL_0173: Expected I4, but got Unknown
			//IL_01d3: Expected Obj, but got I4
			//IL_01dc: Unknown result type (might be due to invalid IL or missing references)
			//IL_01e1: Expected I4, but got Unknown
			if (DataManager.instance != null)
			{
				DataManager instance = DataManager.instance;
				if ((object)DataManager.instance != null)
				{
					if (instance.nowPlayer == null)
					{
						goto IL_01ec;
					}
					DataManager instance2 = DataManager.instance;
					if ((object)DataManager.instance != null)
					{
						PlayerData nowPlayer = instance2.nowPlayer;
						if (instance2.nowPlayer != null)
						{
							if (nowPlayer.currentMonth >= 3 && nowPlayer.currentMonth <= 5)
							{
								return 1;
							}
							if (nowPlayer.currentMonth < 6 || nowPlayer.currentMonth > 8)
							{
								if (nowPlayer.currentMonth >= 9)
								{
									object obj = nowPlayer.currentMonth - 11;
									int num = nowPlayer.currentMonth ^ 0xB;
									int num2 = nowPlayer.currentMonth ^ obj;
									int num3 = num & num2;
									bool flag = num3 < 0;
									bool flag2 = (nint)obj < 0;
									bool flag3 = obj == null;
									bool flag4 = flag2 == flag;
									bool flag5 = !flag3;
									object obj2 = flag5 & flag4;
									return obj2 + 3;
								}
								return 4;
							}
							goto IL_01ec;
						}
					}
				}
				NullReferenceException ex = new NullReferenceException();
				return (int)ex;
			}
			goto IL_01ec;
			IL_01ec:
			return 2;
		}

		public void ApplyDaily()
		{
			//IL_033c: Expected Obj, but got I4
			//IL_036b: Expected Obj, but got I4
			//IL_0511: Expected Obj, but got I4
			//IL_03c2: Expected Obj, but got I4
			int num = SeasonOutfit();
			IsGown = false;
			if (body != null)
			{
				GameObject gameObject = body.gameObject;
				bool activeSelf = gameObject.activeSelf;
				if (!activeSelf)
				{
					GameObject gameObject2 = body.gameObject;
					gameObject2.SetActive(value: true);
				}
			}
			if (bodyTied != null)
			{
				GameObject gameObject3 = bodyTied.gameObject;
				if (gameObject3.activeSelf)
				{
					GameObject gameObject4 = bodyTied.gameObject;
					gameObject4.SetActive(value: false);
				}
			}
			if (gown != null)
			{
				GameObject gameObject5 = gown.gameObject;
				if (gameObject5.activeSelf)
				{
					GameObject gameObject6 = gown.gameObject;
					gameObject6.SetActive(value: false);
				}
			}
			if (clothes != null)
			{
				GameObject gameObject7 = clothes.gameObject;
				bool activeSelf2 = gameObject7.activeSelf;
				if (!activeSelf2)
				{
					GameObject gameObject8 = clothes.gameObject;
					gameObject8.SetActive(value: true);
				}
			}
			if (hair != null)
			{
				GameObject gameObject9 = hair.gameObject;
				bool activeSelf3 = gameObject9.activeSelf;
				if (!activeSelf3)
				{
					GameObject gameObject10 = hair.gameObject;
					gameObject10.SetActive(value: true);
				}
			}
			if (clothes != null && outfits != null)
			{
				Sprite[] array = outfits;
				object obj = num - 1;
				if ((nint)obj < array.Length)
				{
					object obj2 = num - 1;
					if (array[obj2] != null)
					{
						Sprite[] array2 = outfits;
						object obj3 = num - 1;
						clothes.sprite = array2[obj3];
					}
				}
			}
			if (hat != null)
			{
				GameObject gameObject11 = hat.gameObject;
				if (gameObject11.activeSelf)
				{
					GameObject gameObject12 = hat.gameObject;
					gameObject12.SetActive(value: false);
				}
			}
			if (mask != null)
			{
				GameObject gameObject13 = mask.gameObject;
				if (gameObject13.activeSelf)
				{
					GameObject gameObject14 = mask.gameObject;
					gameObject14.SetActive(value: false);
				}
			}
			object obj4 = num - sunglassesOutfit;
			bool flag = obj4 == null;
			Show(sunglasses, flag);
			ResetFace();
		}

		public void ApplyGown()
		{
			IsGown = true;
			if (body != null)
			{
				GameObject gameObject = body.gameObject;
				if (gameObject.activeSelf)
				{
					GameObject gameObject2 = body.gameObject;
					gameObject2.SetActive(value: false);
				}
			}
			if (bodyTied != null)
			{
				GameObject gameObject3 = bodyTied.gameObject;
				bool activeSelf = gameObject3.activeSelf;
				if (!activeSelf)
				{
					GameObject gameObject4 = bodyTied.gameObject;
					gameObject4.SetActive(value: true);
				}
			}
			if (gown != null)
			{
				GameObject gameObject5 = gown.gameObject;
				bool activeSelf2 = gameObject5.activeSelf;
				if (!activeSelf2)
				{
					GameObject gameObject6 = gown.gameObject;
					gameObject6.SetActive(value: true);
				}
			}
			if (clothes != null)
			{
				GameObject gameObject7 = clothes.gameObject;
				if (gameObject7.activeSelf)
				{
					GameObject gameObject8 = clothes.gameObject;
					gameObject8.SetActive(value: false);
				}
			}
			if (hair != null)
			{
				GameObject gameObject9 = hair.gameObject;
				if (gameObject9.activeSelf)
				{
					GameObject gameObject10 = hair.gameObject;
					gameObject10.SetActive(value: false);
				}
			}
			if (hat != null)
			{
				GameObject gameObject11 = hat.gameObject;
				if (gameObject11.activeSelf)
				{
					GameObject gameObject12 = hat.gameObject;
					gameObject12.SetActive(value: false);
				}
			}
			if (mask != null)
			{
				GameObject gameObject13 = mask.gameObject;
				if (gameObject13.activeSelf)
				{
					GameObject gameObject14 = mask.gameObject;
					gameObject14.SetActive(value: false);
				}
			}
			if (sunglasses != null)
			{
				GameObject gameObject15 = sunglasses.gameObject;
				if (gameObject15.activeSelf)
				{
					GameObject gameObject16 = sunglasses.gameObject;
					gameObject16.SetActive(value: false);
				}
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 828 Invalid \"Jump target not found in method: 0x1804A5D80\"");
			throw new NullReferenceException();
		}

		public void SetHat(bool on)
		{
			Show(hat, on);
		}

		public void SetMask(bool on)
		{
			Show(mask, on);
		}

		public void SetSunglasses(bool on)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 2 Invalid \"Jump target not found in method: 0x1804A6260\"");
		}

		public unsafe void ResetFace()
		{
			//IL_01d2: Unknown result type (might be due to invalid IL or missing references)
			//IL_01d7: Expected Ref, but got Unknown
			//IL_01fa: Unknown result type (might be due to invalid IL or missing references)
			//IL_01ff: Expected Ref, but got Unknown
			if (expressions != null)
			{
				bool isBlushing = default;
				bool isContempt = default;
				expressions.SetExpression(defaultEyebrow, defaultEye, defaultMouth, isBlushing, isContempt);
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6C5E]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			Image image = Child(ref *(Image*)(this + 104), "Contempt2");
			if (image != null)
			{
				GameObject gameObject = image.gameObject;
				if (gameObject.activeSelf)
				{
					GameObject gameObject2 = image.gameObject;
					gameObject2.SetActive(value: false);
				}
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6C5F]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			Image image2 = Child(ref *(Image*)(this + 112), "Question");
			if (image2 != null)
			{
				GameObject gameObject3 = image2.gameObject;
				if (gameObject3.activeSelf)
				{
					GameObject gameObject4 = image2.gameObject;
					gameObject4.SetActive(value: false);
				}
			}
		}

		public unsafe void SetFace(int eyebrow, int eye, int mouth, bool blush = false, bool contempt = false, bool contempt2 = false, bool question = false)
		{
			//IL_00a2: Unknown result type (might be due to invalid IL or missing references)
			//IL_00a7: Expected Ref, but got Unknown
			//IL_00f5: Unknown result type (might be due to invalid IL or missing references)
			//IL_00fa: Expected Ref, but got Unknown
			if (expressions != null)
			{
				bool isBlushing = default;
				bool isContempt = default;
				expressions.SetExpression(eyebrow, eye, mouth, isBlushing, isContempt);
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6C5E]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			Image img = Child(ref *(Image*)(this + 104), "Contempt2");
			bool flag = default;
			Show(img, flag);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6C5F]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			Image image = Child(ref *(Image*)(this + 112), "Question");
			Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 131 Invalid \"Jump target not found in method: 0x1804A6260\"");
			throw new NullReferenceException();
		}

		private unsafe Image Contempt2()
		{
			//IL_0039: Unknown result type (might be due to invalid IL or missing references)
			//IL_003e: Expected Ref, but got Unknown
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6C5E]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			return Child(ref *(Image*)(this + 104), "Contempt2");
		}

		private unsafe Image Question()
		{
			//IL_0039: Unknown result type (might be due to invalid IL or missing references)
			//IL_003e: Expected Ref, but got Unknown
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6C5F]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			return Child(ref *(Image*)(this + 112), "Question");
		}

		public unsafe Image Child(ref Image field, string name)
		{
			if (field == null)
			{
				Transform transform = base.transform;
				if ((object)transform == null)
				{
					goto IL_00ce;
				}
				Transform transform2 = transform.Find(name);
				if (transform2 != null)
				{
					if ((object)transform2 == null)
					{
						goto IL_00ce;
					}
					Image component = transform2.GetComponent<Image>();
					ref Image reference = ref *(Image*)component;
				}
			}
			return field;
			IL_00ce:
			return (Image)(object)new NullReferenceException();
		}

		public static void Show(Image img, bool on)
		{
			if (img != null)
			{
				GameObject gameObject = img.gameObject;
				bool activeSelf = gameObject.activeSelf;
				if (activeSelf != on)
				{
					GameObject gameObject2 = img.gameObject;
					gameObject2.SetActive(on);
				}
			}
		}
	}
}
