using System;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.EventSystems;

namespace TMPro.Examples
{
	public class TMP_TextSelector_B : MonoBehaviour, IPointerEnterHandler, IEventSystemHandler, IPointerExitHandler, IPointerClickHandler, IPointerUpHandler
	{
		public RectTransform TextPopup_Prefab_01;

		private RectTransform m_TextPopup_RectTransform;

		private TextMeshProUGUI m_TextPopup_TMPComponent;

		private const string k_LinkText = "You have selected link <#ffff00>";

		private const string k_WordText = "Word Index: <#ffff00>";

		private TextMeshProUGUI m_TextMeshPro;

		private Canvas m_Canvas;

		private Camera m_Camera;

		private bool isHoveringObject;

		private int m_selectedWord = -1;

		private int m_selectedLink;

		private int m_lastIndex = -1;

		private Matrix4x4 m_matrix;

		private TMP_MeshInfo[] m_cachedMeshInfoVertexData;

		private void Awake()
		{
			GameObject gameObject = base.gameObject;
			TextMeshProUGUI component = gameObject.GetComponent<TextMeshProUGUI>();
			m_TextMeshPro = component;
			GameObject gameObject2 = base.gameObject;
			Canvas componentInParent = gameObject2.GetComponentInParent<Canvas>();
			m_Canvas = componentInParent;
			Camera camera = ((m_Canvas.renderMode == RenderMode.ScreenSpaceOverlay) ? null : m_Canvas.worldCamera);
			m_Camera = camera;
			RectTransform textPopup_RectTransform = UnityEngine.Object.Instantiate(TextPopup_Prefab_01);
			m_TextPopup_RectTransform = textPopup_RectTransform;
			Transform parent = m_Canvas.transform;
			m_TextPopup_RectTransform.SetParent(parent, worldPositionStays: false);
			TextMeshProUGUI componentInChildren = m_TextPopup_RectTransform.GetComponentInChildren<TextMeshProUGUI>();
			m_TextPopup_TMPComponent = componentInChildren;
			GameObject gameObject3 = m_TextPopup_RectTransform.gameObject;
			gameObject3.SetActive(value: false);
		}

		private void OnEnable()
		{
			Action<UnityEngine.Object> rhs = ON_TEXT_CHANGED;
			TMPro_EventManager.TEXT_CHANGED_EVENT.Add(rhs);
		}

		private void OnDisable()
		{
			Action<UnityEngine.Object> rhs = ON_TEXT_CHANGED;
			TMPro_EventManager.TEXT_CHANGED_EVENT.Remove(rhs);
		}

		private void ON_TEXT_CHANGED(UnityEngine.Object obj)
		{
			if (obj == m_TextMeshPro)
			{
				TMP_TextInfo textInfo = m_TextMeshPro.textInfo;
				TMP_MeshInfo[] cachedMeshInfoVertexData = textInfo.CopyMeshInfoVertexData();
				m_cachedMeshInfoVertexData = cachedMeshInfoVertexData;
			}
		}

		private unsafe void LateUpdate()
		{
			//IL_0008: Expected Obj, but got Ref
			//IL_12f1: Expected Obj, but got I4
			//IL_0071: Expected VT, but got Ref
			//IL_00cb: Expected I4, but got I8
			//IL_0047: Expected I4, but got I8
			//IL_09ee: Expected VT, but got Ref
			//IL_0fdd: Expected VT, but got Ref
			//IL_018c: Expected Obj, but got I4
			//IL_1071: Expected I4, but got I8
			//IL_0ab0: Expected Obj, but got I4
			//IL_0aba: Unknown result type (might be due to invalid IL or missing references)
			//IL_0abf: Expected Obj, but got Unknown
			//IL_0acf: Expected VT, but got I
			//IL_0cf3: Expected I4, but got I8
			//IL_01c5: Expected Obj, but got I4
			//IL_0b1f: Expected Obj, but got I
			//IL_0b2f: Expected VT, but got I
			//IL_0206: Expected Obj, but got I
			//IL_0216: Unknown result type (might be due to invalid IL or missing references)
			//IL_021b: Expected Obj, but got Unknown
			//IL_0238: Expected VT, but got I
			//IL_10d7: Expected Obj, but got I4
			//IL_10df: Unknown result type (might be due to invalid IL or missing references)
			//IL_10e4: Expected Obj, but got Unknown
			//IL_0d91: Expected Obj, but got I4
			//IL_0d99: Unknown result type (might be due to invalid IL or missing references)
			//IL_0d9e: Expected Obj, but got Unknown
			//IL_0dae: Expected VT, but got I
			//IL_0b63: Unknown result type (might be due to invalid IL or missing references)
			//IL_0b68: Expected Obj, but got Unknown
			//IL_024a: Expected Obj, but got VT
			//IL_0275: Expected Obj, but got I
			//IL_0285: Unknown result type (might be due to invalid IL or missing references)
			//IL_028a: Expected Obj, but got Unknown
			//IL_02a0: Expected Obj, but got I
			//IL_02b0: Unknown result type (might be due to invalid IL or missing references)
			//IL_02b5: Expected Obj, but got Unknown
			//IL_0dfe: Expected Obj, but got I
			//IL_0e0e: Expected VT, but got I
			//IL_02e2: Expected Obj, but got I
			//IL_02f2: Unknown result type (might be due to invalid IL or missing references)
			//IL_02f7: Expected Obj, but got Unknown
			//IL_030d: Expected Obj, but got I
			//IL_115c: Expected VT, but got Ref
			//IL_1165: Expected Ref, but got VT
			//IL_0b9c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0ba1: Expected Obj, but got Unknown
			//IL_0bb1: Expected Obj, but got I
			//IL_031b: Unknown result type (might be due to invalid IL or missing references)
			//IL_0320: Expected Obj, but got Unknown
			//IL_035a: Expected Obj, but got I
			//IL_036a: Unknown result type (might be due to invalid IL or missing references)
			//IL_036f: Expected Obj, but got Unknown
			//IL_0385: Expected Obj, but got I
			//IL_0e42: Unknown result type (might be due to invalid IL or missing references)
			//IL_0e47: Expected Obj, but got Unknown
			//IL_0393: Unknown result type (might be due to invalid IL or missing references)
			//IL_0398: Expected Obj, but got Unknown
			//IL_11a8: Expected VT, but got Ref
			//IL_0bf2: Expected Obj, but got I
			//IL_0c02: Unknown result type (might be due to invalid IL or missing references)
			//IL_0c07: Expected Obj, but got Unknown
			//IL_0c24: Expected VT, but got I
			//IL_03d2: Expected Obj, but got I
			//IL_03e2: Unknown result type (might be due to invalid IL or missing references)
			//IL_03e7: Expected Obj, but got Unknown
			//IL_03fd: Expected Obj, but got I
			//IL_1256: Expected VT, but got Ref
			//IL_0c3f: Expected VT, but got I
			//IL_040b: Unknown result type (might be due to invalid IL or missing references)
			//IL_0410: Expected Obj, but got Unknown
			//IL_0e7b: Unknown result type (might be due to invalid IL or missing references)
			//IL_0e80: Expected Obj, but got Unknown
			//IL_0e90: Expected Obj, but got I
			//IL_0c51: Unknown result type (might be due to invalid IL or missing references)
			//IL_0c56: Expected Obj, but got Unknown
			//IL_11e6: Expected I, but got Obj
			//IL_11f6: Expected Obj, but got I
			//IL_1206: Expected Obj, but got I
			//IL_0c6e: Unknown result type (might be due to invalid IL or missing references)
			//IL_0c73: Expected Obj, but got Unknown
			//IL_1294: Expected I, but got Obj
			//IL_12a4: Expected Obj, but got I
			//IL_12b4: Expected Obj, but got I
			//IL_0c86: Unknown result type (might be due to invalid IL or missing references)
			//IL_0c8b: Expected Obj, but got Unknown
			//IL_1347: Expected VT, but got Ref
			//IL_1347: Expected VT, but got Ref
			//IL_1347: Expected VT, but got Ref
			//IL_135a: Expected VT, but got F4
			//IL_0ed1: Expected Obj, but got I
			//IL_0ee1: Unknown result type (might be due to invalid IL or missing references)
			//IL_0ee6: Expected Obj, but got Unknown
			//IL_0f03: Expected VT, but got I
			//IL_0c99: Unknown result type (might be due to invalid IL or missing references)
			//IL_0c9e: Expected VT, but got Unknown
			//IL_0cab: Unknown result type (might be due to invalid IL or missing references)
			//IL_0cb0: Expected Obj, but got Unknown
			//IL_043d: Unknown result type (might be due to invalid IL or missing references)
			//IL_0442: Expected VT, but got Unknown
			//IL_044f: Expected VT, but got Ref
			//IL_044f: Expected Ref, but got VT
			//IL_0f1e: Expected VT, but got I
			//IL_046e: Expected Obj, but got I
			//IL_047e: Unknown result type (might be due to invalid IL or missing references)
			//IL_0483: Expected Obj, but got Unknown
			//IL_0f30: Unknown result type (might be due to invalid IL or missing references)
			//IL_0f35: Expected Obj, but got Unknown
			//IL_04a5: Unknown result type (might be due to invalid IL or missing references)
			//IL_04aa: Expected VT, but got Unknown
			//IL_04b7: Expected VT, but got Ref
			//IL_04b7: Expected Ref, but got VT
			//IL_04d1: Expected Obj, but got I
			//IL_0f4d: Unknown result type (might be due to invalid IL or missing references)
			//IL_0f52: Expected Obj, but got Unknown
			//IL_04df: Unknown result type (might be due to invalid IL or missing references)
			//IL_04e4: Expected Obj, but got Unknown
			//IL_0f65: Unknown result type (might be due to invalid IL or missing references)
			//IL_0f6a: Expected Obj, but got Unknown
			//IL_0513: Unknown result type (might be due to invalid IL or missing references)
			//IL_0518: Expected VT, but got Unknown
			//IL_0525: Expected VT, but got Ref
			//IL_0525: Expected Ref, but got VT
			//IL_053f: Expected Obj, but got I
			//IL_0f78: Unknown result type (might be due to invalid IL or missing references)
			//IL_0f7d: Expected VT, but got Unknown
			//IL_0f8a: Unknown result type (might be due to invalid IL or missing references)
			//IL_0f8f: Expected Obj, but got Unknown
			//IL_054d: Unknown result type (might be due to invalid IL or missing references)
			//IL_0552: Expected Obj, but got Unknown
			//IL_057e: Unknown result type (might be due to invalid IL or missing references)
			//IL_0583: Expected VT, but got Unknown
			//IL_0590: Expected VT, but got Ref
			//IL_0590: Expected Ref, but got VT
			//IL_05aa: Expected Obj, but got I
			//IL_05b8: Unknown result type (might be due to invalid IL or missing references)
			//IL_05bd: Expected Obj, but got Unknown
			//IL_05f9: Expected Obj, but got I
			//IL_0609: Unknown result type (might be due to invalid IL or missing references)
			//IL_060e: Expected Obj, but got Unknown
			//IL_0624: Expected Obj, but got I
			//IL_0634: Unknown result type (might be due to invalid IL or missing references)
			//IL_0639: Expected Obj, but got Unknown
			//IL_0666: Expected Obj, but got I
			//IL_0676: Unknown result type (might be due to invalid IL or missing references)
			//IL_067b: Expected Obj, but got Unknown
			//IL_0691: Expected Obj, but got I
			//IL_069f: Unknown result type (might be due to invalid IL or missing references)
			//IL_06a4: Expected Obj, but got Unknown
			//IL_06de: Expected Obj, but got I
			//IL_06ee: Unknown result type (might be due to invalid IL or missing references)
			//IL_06f3: Expected Obj, but got Unknown
			//IL_0718: Expected Obj, but got I
			//IL_0726: Unknown result type (might be due to invalid IL or missing references)
			//IL_072b: Expected Obj, but got Unknown
			//IL_0765: Expected Obj, but got I
			//IL_0775: Unknown result type (might be due to invalid IL or missing references)
			//IL_077a: Expected Obj, but got Unknown
			//IL_078a: Expected VT, but got I
			//IL_07a0: Expected Obj, but got I
			//IL_07ae: Unknown result type (might be due to invalid IL or missing references)
			//IL_07b3: Expected Obj, but got Unknown
			//IL_081d: Expected Obj, but got I
			//IL_082d: Unknown result type (might be due to invalid IL or missing references)
			//IL_0832: Expected Obj, but got Unknown
			//IL_084f: Expected VT, but got I
			//IL_086a: Expected Obj, but got I
			//IL_089f: Expected Obj, but got I
			//IL_08c7: Expected Obj, but got I
			//IL_091a: Expected Obj, but got I
			//IL_092a: Unknown result type (might be due to invalid IL or missing references)
			//IL_092f: Expected Obj, but got Unknown
			//IL_0980: Expected Obj, but got I
			//IL_0993: Unknown result type (might be due to invalid IL or missing references)
			//IL_0998: Expected I4, but got Unknown
			//IL_09a6: Expected VT, but got Ref
			//IL_09bf: Expected Ref, but got VT
			object obj2 = default;
			object obj = (object)(&obj2);
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			obj = 0;
			_ = 0;
			_ = 0;
			if (!isHoveringObject)
			{
				if (m_lastIndex != -1)
				{
					RestoreCachedVertexAttributes(m_lastIndex);
					m_lastIndex = -1;
				}
				return;
			}
			Vector3 mousePosition = Input.mousePosition;
			float num2 = default;
			int num = TMP_TextUtilities.FindIntersectingCharacter(m_TextMeshPro, (Vector3)(&num2), m_Camera, visibleOnly: true);
			Vector2 vector = default;
			float num4 = default;
			if (num == -1 || num != m_lastIndex)
			{
				RestoreCachedVertexAttributes(m_lastIndex);
				m_lastIndex = -1;
				if (num != -1 && num != m_lastIndex && (Input.GetKey(KeyCode.LeftShift) || Input.GetKey(KeyCode.RightShift)))
				{
					m_lastIndex = num;
					TMP_TextInfo textInfo = m_TextMeshPro.textInfo;
					TMP_CharacterInfo[] characterInfo = textInfo.characterInfo;
					object obj3 = num * 376;
					TMP_TextInfo textInfo2 = m_TextMeshPro.textInfo;
					TMP_CharacterInfo[] characterInfo2 = textInfo2.characterInfo;
					object obj4 = num * 376;
					TMP_TextInfo textInfo3 = m_TextMeshPro.textInfo;
					TMP_MeshInfo[] meshInfo = textInfo3.meshInfo;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2367 @ rcx_v80+50+v741 @ rdx_v59 (TMPro.TMP_CharacterInfo[])]");
					object obj5 = (nint)0 * (nint)4;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2367 @ rcx_v80+50+v741 @ rdx_v59 (TMPro.TMP_CharacterInfo[])]");
					object obj6 = 0 + obj5;
					object obj7 = obj6 + obj6;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v711 @ rdi_v25 (TMPro.TMP_MeshInfo[])+30+v821 @ rcx_v85*8]");
					TMP_MeshInfo tMP_MeshInfo = (TMP_MeshInfo)0;
					object obj8 = vector + vector;
					float num3 = (float)obj8 * 0.5f;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2529 @ rcx_v82+64+v683 @ rsi_v21 (TMPro.TMP_CharacterInfo[])]");
					object obj9 = (nint)0 * (nint)2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2529 @ rcx_v82+64+v683 @ rsi_v21 (TMPro.TMP_CharacterInfo[])]");
					object obj10 = 0 + obj9;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2529 @ rcx_v82+64+v683 @ rsi_v21 (TMPro.TMP_CharacterInfo[])]");
					object obj11 = (nint)0 * (nint)2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2529 @ rcx_v82+64+v683 @ rsi_v21 (TMPro.TMP_CharacterInfo[])]");
					object obj12 = 0 + obj11;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v712 @ rdi_v26 (TMPro.TMP_MeshInfo)+28+v2654 @ rcx_v87*4]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2529 @ rcx_v82+64+v683 @ rsi_v21 (TMPro.TMP_CharacterInfo[])]");
					object obj13 = (nint)0 * (nint)2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2529 @ rcx_v82+64+v683 @ rsi_v21 (TMPro.TMP_CharacterInfo[])]");
					object obj14 = 0 + obj13;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2529 @ rcx_v82+64+v683 @ rsi_v21 (TMPro.TMP_CharacterInfo[])]");
					object obj15 = (nint)0 + (nint)1;
					object obj16 = obj15 * 2;
					object obj17 = obj15 + obj16;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v712 @ rdi_v26 (TMPro.TMP_MeshInfo)+34+v1747 @ rcx_v89*4]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2529 @ rcx_v82+64+v683 @ rsi_v21 (TMPro.TMP_CharacterInfo[])]");
					object obj18 = (nint)0 * (nint)2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2529 @ rcx_v82+64+v683 @ rsi_v21 (TMPro.TMP_CharacterInfo[])]");
					object obj19 = 0 + obj18;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2529 @ rcx_v82+64+v683 @ rsi_v21 (TMPro.TMP_CharacterInfo[])]");
					object obj20 = (nint)0 + (nint)2;
					object obj21 = obj20 * 2;
					object obj22 = obj20 + obj21;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v712 @ rdi_v26 (TMPro.TMP_MeshInfo)+40+v1749 @ rcx_v91*4]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2529 @ rcx_v82+64+v683 @ rsi_v21 (TMPro.TMP_CharacterInfo[])]");
					object obj23 = (nint)0 * (nint)2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2529 @ rcx_v82+64+v683 @ rsi_v21 (TMPro.TMP_CharacterInfo[])]");
					object obj24 = 0 + obj23;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2529 @ rcx_v82+64+v683 @ rsi_v21 (TMPro.TMP_CharacterInfo[])]");
					object obj25 = (nint)0 + (nint)3;
					object obj26 = obj25 * 2;
					object obj27 = obj25 + obj26;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v712 @ rdi_v26 (TMPro.TMP_MeshInfo)+4C+v1751 @ rcx_v93*4]");
					_ = 0;
					Vector3 vector2 = default;
					object obj28 = default;
					Matrix4x4 matrix4x = Matrix4x4.TRS((Vector3)(&vector2), (Quaternion)(&obj28), (Vector3)(&num2));
					m_matrix = (Matrix4x4)matrix4x.m00;
					_ = matrix4x.m01;
					_ = matrix4x.m02;
					_ = matrix4x.m03;
					Matrix4x4 matrix4x2 = (Matrix4x4)(this + 96);
					Vector3 vector4 = default;
					Vector3 vector3 = ((Matrix4x4*)matrix4x2)->MultiplyPoint3x4((Vector3)(&vector4));
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2529 @ rcx_v82+64+v683 @ rsi_v21 (TMPro.TMP_CharacterInfo[])]");
					object obj29 = (nint)0 * (nint)2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2529 @ rcx_v82+64+v683 @ rsi_v21 (TMPro.TMP_CharacterInfo[])]");
					object obj30 = 0 + obj29;
					_ = vector3.x;
					_ = vector3.z;
					Matrix4x4 matrix4x3 = (Matrix4x4)(this + 96);
					Vector3 vector5 = ((Matrix4x4*)matrix4x3)->MultiplyPoint3x4((Vector3)(&num4));
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2529 @ rcx_v82+64+v683 @ rsi_v21 (TMPro.TMP_CharacterInfo[])]");
					object obj31 = (nint)0 + (nint)1;
					object obj32 = obj31 * 2;
					object obj33 = obj31 + obj32;
					_ = vector5.x;
					_ = vector5.z;
					Matrix4x4 matrix4x4 = (Matrix4x4)(this + 96);
					Vector3 vector6 = ((Matrix4x4*)matrix4x4)->MultiplyPoint3x4((Vector3)(&num4));
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2529 @ rcx_v82+64+v683 @ rsi_v21 (TMPro.TMP_CharacterInfo[])]");
					object obj34 = (nint)0 + (nint)2;
					object obj35 = obj34 * 2;
					object obj36 = obj34 + obj35;
					_ = vector6.x;
					_ = vector6.z;
					Matrix4x4 matrix4x5 = (Matrix4x4)(this + 96);
					Vector3 vector7 = ((Matrix4x4*)matrix4x5)->MultiplyPoint3x4((Vector3)(&num4));
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2529 @ rcx_v82+64+v683 @ rsi_v21 (TMPro.TMP_CharacterInfo[])]");
					object obj37 = (nint)0 + (nint)3;
					object obj38 = obj37 * 2;
					object obj39 = obj37 + obj38;
					_ = vector7.x;
					_ = vector7.z;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2529 @ rcx_v82+64+v683 @ rsi_v21 (TMPro.TMP_CharacterInfo[])]");
					object obj40 = (nint)0 * (nint)2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2529 @ rcx_v82+64+v683 @ rsi_v21 (TMPro.TMP_CharacterInfo[])]");
					object obj41 = 0 + obj40;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2529 @ rcx_v82+64+v683 @ rsi_v21 (TMPro.TMP_CharacterInfo[])]");
					object obj42 = (nint)0 * (nint)2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2529 @ rcx_v82+64+v683 @ rsi_v21 (TMPro.TMP_CharacterInfo[])]");
					object obj43 = 0 + obj42;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v712 @ rdi_v26 (TMPro.TMP_MeshInfo)+28+v2823 @ rcx_v111*4]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2529 @ rcx_v82+64+v683 @ rsi_v21 (TMPro.TMP_CharacterInfo[])]");
					object obj44 = (nint)0 * (nint)2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2529 @ rcx_v82+64+v683 @ rsi_v21 (TMPro.TMP_CharacterInfo[])]");
					object obj45 = 0 + obj44;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2529 @ rcx_v82+64+v683 @ rsi_v21 (TMPro.TMP_CharacterInfo[])]");
					object obj46 = (nint)0 + (nint)1;
					object obj47 = obj46 * 2;
					object obj48 = obj46 + obj47;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v712 @ rdi_v26 (TMPro.TMP_MeshInfo)+34+v1761 @ rcx_v113*4]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2529 @ rcx_v82+64+v683 @ rsi_v21 (TMPro.TMP_CharacterInfo[])]");
					object obj49 = (nint)0 * (nint)2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2529 @ rcx_v82+64+v683 @ rsi_v21 (TMPro.TMP_CharacterInfo[])]");
					object obj50 = 0 + obj49;
					float num5 = num3 + (float)vector;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2529 @ rcx_v82+64+v683 @ rsi_v21 (TMPro.TMP_CharacterInfo[])]");
					object obj51 = (nint)0 + (nint)2;
					object obj52 = obj51 * 2;
					object obj53 = obj51 + obj52;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v712 @ rdi_v26 (TMPro.TMP_MeshInfo)+40+v1763 @ rcx_v115*4]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2529 @ rcx_v82+64+v683 @ rsi_v21 (TMPro.TMP_CharacterInfo[])]");
					object obj54 = (nint)0 * (nint)2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2529 @ rcx_v82+64+v683 @ rsi_v21 (TMPro.TMP_CharacterInfo[])]");
					object obj55 = 0 + obj54;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v712 @ rdi_v26 (TMPro.TMP_MeshInfo)+4C+v1765 @ rcx_v117*4]");
					TMP_WordInfo tMP_WordInfo = (TMP_WordInfo)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2529 @ rcx_v82+64+v683 @ rsi_v21 (TMPro.TMP_CharacterInfo[])]");
					object obj56 = (nint)0 + (nint)3;
					object obj57 = obj56 * 2;
					object obj58 = obj56 + obj57;
					_ = 4290838527L;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v712 @ rdi_v26 (TMPro.TMP_MeshInfo)+4C+v1765 @ rcx_v117*4]");
					_ = 0;
					TMP_TextInfo textInfo4 = m_TextMeshPro.textInfo;
					TMP_MeshInfo[] meshInfo2 = textInfo4.meshInfo;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2367 @ rcx_v80+50+v741 @ rdx_v59 (TMPro.TMP_CharacterInfo[])]");
					object obj59 = (nint)0 * (nint)4;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2367 @ rcx_v80+50+v741 @ rdx_v59 (TMPro.TMP_CharacterInfo[])]");
					object obj60 = 0 + obj59;
					object obj61 = obj60 + obj60;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v746 @ rdx_v70 (TMPro.TMP_MeshInfo[])+58+v823 @ rcx_v121*8]");
					TMP_MeshInfo tMP_MeshInfo2 = (TMP_MeshInfo)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2529 @ rcx_v82+64+v683 @ rsi_v21 (TMPro.TMP_CharacterInfo[])]");
					object obj62 = (nint)0 + (nint)1;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1+D0]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1+D0]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2529 @ rcx_v82+64+v683 @ rsi_v21 (TMPro.TMP_CharacterInfo[])]");
					object obj63 = (nint)0 + (nint)2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1+D0]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2529 @ rcx_v82+64+v683 @ rsi_v21 (TMPro.TMP_CharacterInfo[])]");
					object obj64 = (nint)0 + (nint)3;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1+D0]");
					_ = 0;
					TMP_TextInfo textInfo5 = m_TextMeshPro.textInfo;
					TMP_MeshInfo[] meshInfo3 = textInfo5.meshInfo;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2367 @ rcx_v80+50+v741 @ rdx_v59 (TMPro.TMP_CharacterInfo[])]");
					object obj65 = (nint)0 * (nint)4;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2367 @ rcx_v80+50+v741 @ rdx_v59 (TMPro.TMP_CharacterInfo[])]");
					object obj66 = 0 + obj65;
					object obj67 = obj66 + obj66;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v749 @ rdx_v73 (TMPro.TMP_MeshInfo[])+20+v2857 @ rcx_v127*8]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v749 @ rdx_v73 (TMPro.TMP_MeshInfo[])+30+v2857 @ rcx_v127*8]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v749 @ rdx_v73 (TMPro.TMP_MeshInfo[])+40+v2857 @ rcx_v127*8]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v749 @ rdx_v73 (TMPro.TMP_MeshInfo[])+50+v2857 @ rcx_v127*8]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v749 @ rdx_v73 (TMPro.TMP_MeshInfo[])+60+v2857 @ rcx_v127*8]");
					obj = 0;
					int dst = tMP_MeshInfo.normals - 4;
					TMP_MeshInfo tMP_MeshInfo3 = (TMP_MeshInfo)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 64));
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2529 @ rcx_v82+64+v683 @ rsi_v21 (TMPro.TMP_CharacterInfo[])]");
					((TMP_MeshInfo*)tMP_MeshInfo3)->SwapVertexData(0, dst);
					m_TextMeshPro.UpdateVertexData(TMP_VertexDataUpdateFlags.All);
				}
			}
			Vector3 mousePosition2 = Input.mousePosition;
			int num6 = TMP_TextUtilities.FindIntersectingWord(m_TextMeshPro, (Vector3)(&num4), m_Camera);
			if (m_TextPopup_RectTransform != null && m_selectedWord != -1)
			{
				if (num6 != -1 && num6 == m_selectedWord)
				{
					goto IL_139a;
				}
				TMP_TextInfo textInfo6 = m_TextMeshPro.textInfo;
				TMP_WordInfo[] wordInfo = textInfo6.wordInfo;
				object obj68 = m_selectedWord * 2;
				object obj69 = m_selectedWord + obj68;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v752 @ rdx_v46 (TMPro.TMP_WordInfo[])+20+v2447 @ rcx_v60*8]");
				TMP_WordInfo tMP_WordInfo = (TMP_WordInfo)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v752 @ rdx_v46 (TMPro.TMP_WordInfo[])+30+v2447 @ rcx_v60*8]");
				_ = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1-80]");
				if ((nint)0 > (nint)0)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm2,8\"");
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v752 @ rdx_v46 (TMPro.TMP_WordInfo[])+20+v2447 @ rcx_v60*8]");
					object obj70 = -0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v752 @ rdx_v46 (TMPro.TMP_WordInfo[])+20+v2447 @ rcx_v60*8]");
					TMP_WordInfo tMP_WordInfo2 = (TMP_WordInfo)0;
					object obj80;
					do
					{
						TMP_TextInfo textInfo7 = m_TextMeshPro.textInfo;
						TMP_CharacterInfo[] characterInfo3 = textInfo7.characterInfo;
						object obj71 = tMP_WordInfo2 * 376;
						TMP_TextInfo textInfo8 = m_TextMeshPro.textInfo;
						TMP_CharacterInfo[] characterInfo4 = textInfo8.characterInfo;
						object obj72 = tMP_WordInfo2 * 376;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2677 @ rcx_v67+64+v685 @ rsi_v18 (TMPro.TMP_CharacterInfo[])]");
						object obj73 = 0;
						TMP_TextInfo textInfo9 = m_TextMeshPro.textInfo;
						TMP_MeshInfo[] meshInfo4 = textInfo9.meshInfo;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2600 @ rcx_v65+50+v755 @ rdx_v51 (TMPro.TMP_CharacterInfo[])]");
						object obj74 = (nint)0 * (nint)4;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2600 @ rcx_v65+50+v755 @ rdx_v51 (TMPro.TMP_CharacterInfo[])]");
						object obj75 = 0 + obj74;
						object obj76 = obj75 + obj75;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v714 @ rdi_v22 (TMPro.TMP_MeshInfo[])+58+v829 @ rcx_v70*8]");
						TMP_MeshInfo tMP_MeshInfo4 = (TMP_MeshInfo)0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v715 @ rdi_v23 (TMPro.TMP_MeshInfo)+20+v686 @ rsi_v19*4]");
						Color32 color = ((Color32)0).Tint(1.33333f);
						object obj77 = obj73 + 1;
						object obj78 = obj73 + 2;
						object obj79 = obj73 + 3;
						tMP_WordInfo2 = (TMP_WordInfo)(tMP_WordInfo2 + 1);
						obj80 = tMP_WordInfo2 + obj70;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v752 @ rdx_v46 (TMPro.TMP_WordInfo[])+30+v2447 @ rcx_v60*8]");
					}
					while ((nint)obj80 < 0);
				}
				m_TextMeshPro.UpdateVertexData(TMP_VertexDataUpdateFlags.All);
				m_selectedWord = -1;
			}
			if (num6 != -1 && num6 != m_selectedWord && !Input.GetKey(KeyCode.LeftShift) && !Input.GetKey(KeyCode.RightShift))
			{
				m_selectedWord = num6;
				TMP_TextInfo textInfo10 = m_TextMeshPro.textInfo;
				TMP_WordInfo[] wordInfo2 = textInfo10.wordInfo;
				object obj81 = num6 * 2;
				object obj82 = num6 + obj81;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v761 @ rdx_v37 (TMPro.TMP_WordInfo[])+20+v2544 @ rcx_v44*8]");
				TMP_WordInfo tMP_WordInfo = (TMP_WordInfo)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v761 @ rdx_v37 (TMPro.TMP_WordInfo[])+30+v2544 @ rcx_v44*8]");
				_ = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1-80]");
				if ((nint)0 > (nint)0)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm2,8\"");
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v761 @ rdx_v37 (TMPro.TMP_WordInfo[])+20+v2544 @ rcx_v44*8]");
					object obj83 = -0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v761 @ rdx_v37 (TMPro.TMP_WordInfo[])+20+v2544 @ rcx_v44*8]");
					TMP_WordInfo tMP_WordInfo3 = (TMP_WordInfo)0;
					object obj93;
					do
					{
						TMP_TextInfo textInfo11 = m_TextMeshPro.textInfo;
						TMP_CharacterInfo[] characterInfo5 = textInfo11.characterInfo;
						object obj84 = tMP_WordInfo3 * 376;
						TMP_TextInfo textInfo12 = m_TextMeshPro.textInfo;
						TMP_CharacterInfo[] characterInfo6 = textInfo12.characterInfo;
						object obj85 = tMP_WordInfo3 * 376;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2704 @ rcx_v51+64+v690 @ rsi_v14 (TMPro.TMP_CharacterInfo[])]");
						object obj86 = 0;
						TMP_TextInfo textInfo13 = m_TextMeshPro.textInfo;
						TMP_MeshInfo[] meshInfo5 = textInfo13.meshInfo;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2668 @ rcx_v49+50+v764 @ rdx_v42 (TMPro.TMP_CharacterInfo[])]");
						object obj87 = (nint)0 * (nint)4;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2668 @ rcx_v49+50+v764 @ rdx_v42 (TMPro.TMP_CharacterInfo[])]");
						object obj88 = 0 + obj87;
						object obj89 = obj88 + obj88;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v719 @ rdi_v18 (TMPro.TMP_MeshInfo[])+58+v835 @ rcx_v54*8]");
						TMP_MeshInfo tMP_MeshInfo5 = (TMP_MeshInfo)0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v720 @ rdi_v19 (TMPro.TMP_MeshInfo)+20+v691 @ rsi_v15*4]");
						Color32 color2 = ((Color32)0).Tint(0.75f);
						object obj90 = obj86 + 1;
						object obj91 = obj86 + 2;
						object obj92 = obj86 + 3;
						tMP_WordInfo3 = (TMP_WordInfo)(tMP_WordInfo3 + 1);
						obj93 = obj83 + tMP_WordInfo3;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v761 @ rdx_v37 (TMPro.TMP_WordInfo[])+30+v2544 @ rcx_v44*8]");
					}
					while ((nint)obj93 < 0);
				}
				m_TextMeshPro.UpdateVertexData(TMP_VertexDataUpdateFlags.All);
			}
			goto IL_139a;
			IL_139a:
			Vector3 mousePosition3 = Input.mousePosition;
			int num7 = TMP_TextUtilities.FindIntersectingLink(m_TextMeshPro, (Vector3)(&num4), m_Camera);
			if ((num7 == -1 && m_selectedLink != num7) || num7 != m_selectedLink)
			{
				GameObject gameObject = m_TextPopup_RectTransform.gameObject;
				gameObject.SetActive(value: false);
				m_selectedLink = -1;
			}
			if (num7 == -1 || num7 == m_selectedLink)
			{
				return;
			}
			m_selectedLink = num7;
			TMP_TextInfo textInfo14 = m_TextMeshPro.textInfo;
			TMP_LinkInfo[] linkInfo = textInfo14.linkInfo;
			object obj94 = num7 * 4;
			object obj95 = num7 + obj94;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v772 @ rdx_v15 (TMPro.TMP_LinkInfo[])+20+v2597 @ rcx_v20*8]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v772 @ rdx_v15 (TMPro.TMP_LinkInfo[])+30+v2597 @ rcx_v20*8]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v772 @ rdx_v15 (TMPro.TMP_LinkInfo[])+40+v2597 @ rcx_v20*8]");
			_ = 0;
			RectTransform rectTransform = m_TextMeshPro.rectTransform;
			Vector3 mousePosition4 = Input.mousePosition;
			bool flag = RectTransformUtility.ScreenPointToWorldPointInRectangle(rectTransform, vector, m_Camera, out var worldPoint);
			TMP_LinkInfo tMP_LinkInfo = (TMP_LinkInfo)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 112));
			string linkID = ((TMP_LinkInfo*)tMP_LinkInfo)->GetLinkID();
			if (linkID == "id_01")
			{
				m_TextPopup_RectTransform.position = (Vector3)(&num4);
				GameObject gameObject2 = m_TextPopup_RectTransform.gameObject;
				gameObject2.SetActive(value: true);
				TextMeshProUGUI textPopup_TMPComponent = m_TextPopup_TMPComponent;
				nint num8 = (nint)textPopup_TMPComponent;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2788 @ r8_v21 (Il2CppClass<TMPro.TextMeshProUGUI>)+558]");
				object obj96 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2788 @ r8_v21 (Il2CppClass<TMPro.TextMeshProUGUI>)+560]");
				object obj97 = 0;
				Vector3 vector8 = worldPoint;
				object obj98 = "You have selected link <#ffff00> ID 01";
			}
			else
			{
				if (!(linkID == "id_02"))
				{
					return;
				}
				m_TextPopup_RectTransform.position = (Vector3)(&num4);
				GameObject gameObject3 = m_TextPopup_RectTransform.gameObject;
				gameObject3.SetActive(value: true);
				TextMeshProUGUI textPopup_TMPComponent = m_TextPopup_TMPComponent;
				nint num9 = (nint)textPopup_TMPComponent;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2800 @ r8_v17 (Il2CppClass<TMPro.TextMeshProUGUI>)+558]");
				object obj96 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2800 @ r8_v17 (Il2CppClass<TMPro.TextMeshProUGUI>)+560]");
				object obj97 = 0;
				Vector3 vector8 = worldPoint;
				object obj98 = "You have selected link <#ffff00> ID 02";
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v2798 @ rax_v28 (should have been resolved before IL gen)");
		}

		public void OnPointerEnter(PointerEventData eventData)
		{
			isHoveringObject = true;
		}

		public void OnPointerExit(PointerEventData eventData)
		{
			isHoveringObject = false;
		}

		public void OnPointerClick(PointerEventData eventData)
		{
		}

		public void OnPointerUp(PointerEventData eventData)
		{
		}

		private void RestoreCachedVertexAttributes(int index)
		{
			//IL_0044: Expected Obj, but got I4
			//IL_0094: Expected Obj, but got I4
			//IL_00d7: Expected Obj, but got I4
			//IL_00e7: Expected Obj, but got I
			//IL_0102: Expected Obj, but got I
			//IL_0112: Unknown result type (might be due to invalid IL or missing references)
			//IL_0117: Expected Obj, but got Unknown
			//IL_0134: Expected VT, but got I
			//IL_0175: Expected Obj, but got I
			//IL_0185: Unknown result type (might be due to invalid IL or missing references)
			//IL_018a: Expected Obj, but got Unknown
			//IL_01b2: Expected Obj, but got I
			//IL_01c2: Unknown result type (might be due to invalid IL or missing references)
			//IL_01c7: Expected Obj, but got Unknown
			//IL_01d0: Unknown result type (might be due to invalid IL or missing references)
			//IL_01d5: Expected Obj, but got Unknown
			//IL_01f0: Expected Obj, but got I
			//IL_0200: Unknown result type (might be due to invalid IL or missing references)
			//IL_0205: Expected Obj, but got Unknown
			//IL_0235: Expected Obj, but got I
			//IL_0243: Unknown result type (might be due to invalid IL or missing references)
			//IL_0248: Expected Obj, but got Unknown
			//IL_025e: Unknown result type (might be due to invalid IL or missing references)
			//IL_0263: Expected Obj, but got Unknown
			//IL_0279: Expected Obj, but got I
			//IL_0287: Unknown result type (might be due to invalid IL or missing references)
			//IL_028c: Expected Obj, but got Unknown
			//IL_02a2: Unknown result type (might be due to invalid IL or missing references)
			//IL_02a7: Expected Obj, but got Unknown
			//IL_02b7: Unknown result type (might be due to invalid IL or missing references)
			//IL_02bc: Expected Obj, but got Unknown
			//IL_02ec: Expected Obj, but got I
			//IL_02fa: Unknown result type (might be due to invalid IL or missing references)
			//IL_02ff: Expected Obj, but got Unknown
			//IL_0315: Unknown result type (might be due to invalid IL or missing references)
			//IL_031a: Expected Obj, but got Unknown
			//IL_0330: Expected Obj, but got I
			//IL_033e: Unknown result type (might be due to invalid IL or missing references)
			//IL_0343: Expected Obj, but got Unknown
			//IL_0359: Unknown result type (might be due to invalid IL or missing references)
			//IL_035e: Expected Obj, but got Unknown
			//IL_036e: Unknown result type (might be due to invalid IL or missing references)
			//IL_0373: Expected Obj, but got Unknown
			//IL_03a3: Expected Obj, but got I
			//IL_03b1: Unknown result type (might be due to invalid IL or missing references)
			//IL_03b6: Expected Obj, but got Unknown
			//IL_03cc: Unknown result type (might be due to invalid IL or missing references)
			//IL_03d1: Expected Obj, but got Unknown
			//IL_03e7: Expected Obj, but got I
			//IL_03f5: Unknown result type (might be due to invalid IL or missing references)
			//IL_03fa: Expected Obj, but got Unknown
			//IL_0410: Unknown result type (might be due to invalid IL or missing references)
			//IL_0415: Expected Obj, but got Unknown
			//IL_0425: Unknown result type (might be due to invalid IL or missing references)
			//IL_042a: Expected Obj, but got Unknown
			//IL_048f: Expected Obj, but got I
			//IL_049f: Unknown result type (might be due to invalid IL or missing references)
			//IL_04a4: Expected Obj, but got Unknown
			//IL_04c1: Expected VT, but got I
			//IL_04dc: Expected Obj, but got I
			//IL_04ec: Unknown result type (might be due to invalid IL or missing references)
			//IL_04f1: Expected Obj, but got Unknown
			//IL_050e: Expected VT, but got I
			//IL_0536: Expected Obj, but got I
			//IL_0551: Expected Obj, but got I
			//IL_0579: Expected Obj, but got I
			//IL_0594: Expected Obj, but got I
			//IL_05bc: Expected Obj, but got I
			//IL_05d7: Expected Obj, but got I
			//IL_060e: Expected Obj, but got I
			//IL_061e: Unknown result type (might be due to invalid IL or missing references)
			//IL_0623: Expected Obj, but got Unknown
			//IL_0640: Expected VT, but got I
			//IL_0681: Expected Obj, but got I
			//IL_0691: Unknown result type (might be due to invalid IL or missing references)
			//IL_0696: Expected Obj, but got Unknown
			//IL_06b3: Expected VT, but got I
			//IL_06ce: Expected Obj, but got I
			//IL_06f6: Expected Obj, but got I
			//IL_0726: Expected Obj, but got I
			//IL_0734: Unknown result type (might be due to invalid IL or missing references)
			//IL_0739: Expected Obj, but got Unknown
			//IL_075c: Expected Obj, but got I
			//IL_076a: Unknown result type (might be due to invalid IL or missing references)
			//IL_076f: Expected Obj, but got Unknown
			//IL_079f: Expected Obj, but got I
			//IL_07ad: Unknown result type (might be due to invalid IL or missing references)
			//IL_07b2: Expected Obj, but got Unknown
			//IL_07d5: Expected Obj, but got I
			//IL_07e3: Unknown result type (might be due to invalid IL or missing references)
			//IL_07e8: Expected Obj, but got Unknown
			//IL_0818: Expected Obj, but got I
			//IL_0826: Unknown result type (might be due to invalid IL or missing references)
			//IL_082b: Expected Obj, but got Unknown
			//IL_084e: Expected Obj, but got I
			//IL_085c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0861: Expected Obj, but got Unknown
			//IL_08a0: Expected Obj, but got I
			//IL_08a9: Unknown result type (might be due to invalid IL or missing references)
			//IL_08ae: Expected Obj, but got Unknown
			//IL_08d8: Expected VT, but got I
			//IL_0919: Expected Obj, but got I
			//IL_0922: Unknown result type (might be due to invalid IL or missing references)
			//IL_0927: Expected Obj, but got Unknown
			//IL_0951: Expected VT, but got I
			//IL_096c: Expected Obj, but got I
			//IL_09a1: Expected Obj, but got I
			//IL_09d6: Expected Obj, but got I
			//IL_09f1: Expected Obj, but got I
			//IL_0a26: Expected Obj, but got I
			//IL_0a41: Expected Obj, but got I
			//IL_0a7c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0a81: Expected Obj, but got Unknown
			//IL_0aaa: Unknown result type (might be due to invalid IL or missing references)
			//IL_0aaf: Expected Obj, but got Unknown
			//IL_0ab8: Unknown result type (might be due to invalid IL or missing references)
			//IL_0abd: Expected Obj, but got Unknown
			//IL_0acb: Unknown result type (might be due to invalid IL or missing references)
			//IL_0ad0: Expected Obj, but got Unknown
			//IL_0ae6: Unknown result type (might be due to invalid IL or missing references)
			//IL_0aeb: Expected Obj, but got Unknown
			//IL_0af9: Unknown result type (might be due to invalid IL or missing references)
			//IL_0afe: Expected Obj, but got Unknown
			//IL_0b2e: Unknown result type (might be due to invalid IL or missing references)
			//IL_0b33: Expected Obj, but got Unknown
			//IL_0b41: Unknown result type (might be due to invalid IL or missing references)
			//IL_0b46: Expected Obj, but got Unknown
			//IL_0b5c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0b61: Expected Obj, but got Unknown
			//IL_0b6a: Unknown result type (might be due to invalid IL or missing references)
			//IL_0b6f: Expected Obj, but got Unknown
			//IL_0b7d: Unknown result type (might be due to invalid IL or missing references)
			//IL_0b82: Expected Obj, but got Unknown
			//IL_0b98: Unknown result type (might be due to invalid IL or missing references)
			//IL_0b9d: Expected Obj, but got Unknown
			//IL_0bad: Unknown result type (might be due to invalid IL or missing references)
			//IL_0bb2: Expected Obj, but got Unknown
			//IL_0bd5: Unknown result type (might be due to invalid IL or missing references)
			//IL_0bda: Expected Obj, but got Unknown
			//IL_0be8: Unknown result type (might be due to invalid IL or missing references)
			//IL_0bed: Expected Obj, but got Unknown
			//IL_0c03: Unknown result type (might be due to invalid IL or missing references)
			//IL_0c08: Expected Obj, but got Unknown
			//IL_0c11: Unknown result type (might be due to invalid IL or missing references)
			//IL_0c16: Expected Obj, but got Unknown
			//IL_0c24: Unknown result type (might be due to invalid IL or missing references)
			//IL_0c29: Expected Obj, but got Unknown
			//IL_0c3f: Unknown result type (might be due to invalid IL or missing references)
			//IL_0c44: Expected Obj, but got Unknown
			//IL_0c54: Unknown result type (might be due to invalid IL or missing references)
			//IL_0c59: Expected Obj, but got Unknown
			//IL_0c7c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0c81: Expected Obj, but got Unknown
			//IL_0c8f: Unknown result type (might be due to invalid IL or missing references)
			//IL_0c94: Expected Obj, but got Unknown
			//IL_0caa: Unknown result type (might be due to invalid IL or missing references)
			//IL_0caf: Expected Obj, but got Unknown
			//IL_0cb8: Unknown result type (might be due to invalid IL or missing references)
			//IL_0cbd: Expected Obj, but got Unknown
			//IL_0ccb: Unknown result type (might be due to invalid IL or missing references)
			//IL_0cd0: Expected Obj, but got Unknown
			//IL_0ce6: Unknown result type (might be due to invalid IL or missing references)
			//IL_0ceb: Expected Obj, but got Unknown
			//IL_0cfb: Unknown result type (might be due to invalid IL or missing references)
			//IL_0d00: Expected Obj, but got Unknown
			//IL_0d3f: Expected Obj, but got I
			//IL_0d4f: Unknown result type (might be due to invalid IL or missing references)
			//IL_0d54: Expected Obj, but got Unknown
			//IL_0d71: Expected VT, but got I
			//IL_0db2: Expected Obj, but got I
			//IL_0dc2: Unknown result type (might be due to invalid IL or missing references)
			//IL_0dc7: Expected Obj, but got Unknown
			//IL_0de4: Expected VT, but got I
			//IL_0dff: Unknown result type (might be due to invalid IL or missing references)
			//IL_0e04: Expected Obj, but got Unknown
			//IL_0e12: Unknown result type (might be due to invalid IL or missing references)
			//IL_0e17: Expected Obj, but got Unknown
			//IL_0e32: Unknown result type (might be due to invalid IL or missing references)
			//IL_0e37: Expected Obj, but got Unknown
			//IL_0e45: Unknown result type (might be due to invalid IL or missing references)
			//IL_0e4a: Expected Obj, but got Unknown
			//IL_0e65: Unknown result type (might be due to invalid IL or missing references)
			//IL_0e6a: Expected Obj, but got Unknown
			//IL_0e78: Unknown result type (might be due to invalid IL or missing references)
			//IL_0e7d: Expected Obj, but got Unknown
			//IL_0eb4: Expected Obj, but got I
			//IL_0ec4: Unknown result type (might be due to invalid IL or missing references)
			//IL_0ec9: Expected Obj, but got Unknown
			//IL_0ee6: Expected VT, but got I
			//IL_0f27: Expected Obj, but got I
			//IL_0f37: Unknown result type (might be due to invalid IL or missing references)
			//IL_0f3c: Expected Obj, but got Unknown
			//IL_0f59: Expected VT, but got I
			//IL_0f67: Unknown result type (might be due to invalid IL or missing references)
			//IL_0f6c: Expected Obj, but got Unknown
			//IL_0f87: Unknown result type (might be due to invalid IL or missing references)
			//IL_0f8c: Expected Obj, but got Unknown
			//IL_0faf: Unknown result type (might be due to invalid IL or missing references)
			//IL_0fb4: Expected Obj, but got Unknown
			//IL_0fc2: Unknown result type (might be due to invalid IL or missing references)
			//IL_0fc7: Expected Obj, but got Unknown
			//IL_0fdd: Unknown result type (might be due to invalid IL or missing references)
			//IL_0fe2: Expected Obj, but got Unknown
			//IL_0ff0: Unknown result type (might be due to invalid IL or missing references)
			//IL_0ff5: Expected Obj, but got Unknown
			//IL_1018: Unknown result type (might be due to invalid IL or missing references)
			//IL_101d: Expected Obj, but got Unknown
			//IL_102b: Unknown result type (might be due to invalid IL or missing references)
			//IL_1030: Expected Obj, but got Unknown
			//IL_1039: Unknown result type (might be due to invalid IL or missing references)
			//IL_103e: Expected Obj, but got Unknown
			//IL_1059: Unknown result type (might be due to invalid IL or missing references)
			//IL_105e: Expected Obj, but got Unknown
			//IL_1081: Unknown result type (might be due to invalid IL or missing references)
			//IL_1086: Expected Obj, but got Unknown
			//IL_1094: Unknown result type (might be due to invalid IL or missing references)
			//IL_1099: Expected Obj, but got Unknown
			//IL_10a2: Unknown result type (might be due to invalid IL or missing references)
			//IL_10a7: Expected Obj, but got Unknown
			//IL_10c2: Unknown result type (might be due to invalid IL or missing references)
			//IL_10c7: Expected Obj, but got Unknown
			//IL_1106: Expected Obj, but got I
			//IL_110f: Unknown result type (might be due to invalid IL or missing references)
			//IL_1114: Expected Obj, but got Unknown
			//IL_113e: Expected VT, but got I
			//IL_117f: Expected Obj, but got I
			//IL_1188: Unknown result type (might be due to invalid IL or missing references)
			//IL_118d: Expected Obj, but got Unknown
			//IL_11b7: Expected VT, but got I
			//IL_11df: Unknown result type (might be due to invalid IL or missing references)
			//IL_11e4: Expected Obj, but got Unknown
			//IL_11f2: Unknown result type (might be due to invalid IL or missing references)
			//IL_11f7: Expected Obj, but got Unknown
			//IL_121f: Unknown result type (might be due to invalid IL or missing references)
			//IL_1224: Expected Obj, but got Unknown
			//IL_1232: Unknown result type (might be due to invalid IL or missing references)
			//IL_1237: Expected Obj, but got Unknown
			//IL_125f: Unknown result type (might be due to invalid IL or missing references)
			//IL_1264: Expected Obj, but got Unknown
			//IL_1272: Unknown result type (might be due to invalid IL or missing references)
			//IL_1277: Expected Obj, but got Unknown
			if (index != -1)
			{
				TMP_TextInfo textInfo = m_TextMeshPro.textInfo;
				object obj = textInfo.characterCount - 1;
				if (index <= (nint)obj)
				{
					TMP_TextInfo textInfo2 = m_TextMeshPro.textInfo;
					TMP_CharacterInfo[] characterInfo = textInfo2.characterInfo;
					object obj2 = index * 376;
					TMP_TextInfo textInfo3 = m_TextMeshPro.textInfo;
					TMP_CharacterInfo[] characterInfo2 = textInfo3.characterInfo;
					TMP_MeshInfo[] cachedMeshInfoVertexData = m_cachedMeshInfoVertexData;
					object obj3 = index * 376;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v215 @ rcx_v9+64+v193 @ rdx_v8 (TMPro.TMP_CharacterInfo[])]");
					object obj4 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1788 @ rcx_v7+50+v133 @ rdi_v6 (TMPro.TMP_CharacterInfo[])]");
					object obj5 = (nint)0 * (nint)4;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1788 @ rcx_v7+50+v133 @ rdi_v6 (TMPro.TMP_CharacterInfo[])]");
					object obj6 = 0 + obj5;
					object obj7 = obj6 + obj6;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v124 @ rbp_v6 (TMPro.TMP_MeshInfo[])+30+v1790 @ rcx_v11*8]");
					TMP_MeshInfo tMP_MeshInfo = (TMP_MeshInfo)0;
					TMP_TextInfo textInfo4 = m_TextMeshPro.textInfo;
					TMP_MeshInfo[] meshInfo = textInfo4.meshInfo;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1788 @ rcx_v7+50+v133 @ rdi_v6 (TMPro.TMP_CharacterInfo[])]");
					object obj8 = (nint)0 * (nint)4;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1788 @ rcx_v7+50+v133 @ rdi_v6 (TMPro.TMP_CharacterInfo[])]");
					object obj9 = 0 + obj8;
					object obj10 = obj9 + obj9;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v215 @ rcx_v9+64+v193 @ rdx_v8 (TMPro.TMP_CharacterInfo[])]");
					object obj11 = (nint)0 * (nint)2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v215 @ rcx_v9+64+v193 @ rdx_v8 (TMPro.TMP_CharacterInfo[])]");
					object obj12 = 0 + obj11;
					object obj13 = obj12 * 4;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v215 @ rcx_v9+64+v193 @ rdx_v8 (TMPro.TMP_CharacterInfo[])]");
					object obj14 = (nint)0 * (nint)2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v215 @ rcx_v9+64+v193 @ rdx_v8 (TMPro.TMP_CharacterInfo[])]");
					object obj15 = 0 + obj14;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v195 @ rdx_v10+20+v125 @ rbp_v7 (TMPro.TMP_MeshInfo)]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v195 @ rdx_v10+28+v125 @ rbp_v7 (TMPro.TMP_MeshInfo)]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v215 @ rcx_v9+64+v193 @ rdx_v8 (TMPro.TMP_CharacterInfo[])]");
					object obj16 = (nint)0 + (nint)1;
					object obj17 = obj16 * 2;
					object obj18 = obj16 + obj17;
					object obj19 = obj18 * 4;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v215 @ rcx_v9+64+v193 @ rdx_v8 (TMPro.TMP_CharacterInfo[])]");
					object obj20 = (nint)0 + (nint)1;
					object obj21 = obj20 * 2;
					object obj22 = obj20 + obj21;
					object obj23 = obj22 * 4;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v121 @ r15_v6 (TMPro.TMP_MeshInfo[])+30+v217 @ rcx_v14*8]");
					object obj24 = 0 + obj23;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v959 @ rdx_v11+20+v125 @ rbp_v7 (TMPro.TMP_MeshInfo)]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v959 @ rdx_v11+28+v125 @ rbp_v7 (TMPro.TMP_MeshInfo)]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v215 @ rcx_v9+64+v193 @ rdx_v8 (TMPro.TMP_CharacterInfo[])]");
					object obj25 = (nint)0 + (nint)2;
					object obj26 = obj25 * 2;
					object obj27 = obj25 + obj26;
					object obj28 = obj27 * 4;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v215 @ rcx_v9+64+v193 @ rdx_v8 (TMPro.TMP_CharacterInfo[])]");
					object obj29 = (nint)0 + (nint)2;
					object obj30 = obj29 * 2;
					object obj31 = obj29 + obj30;
					object obj32 = obj31 * 4;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v121 @ r15_v6 (TMPro.TMP_MeshInfo[])+30+v217 @ rcx_v14*8]");
					object obj33 = 0 + obj32;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v960 @ rdx_v12+20+v125 @ rbp_v7 (TMPro.TMP_MeshInfo)]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v960 @ rdx_v12+28+v125 @ rbp_v7 (TMPro.TMP_MeshInfo)]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v215 @ rcx_v9+64+v193 @ rdx_v8 (TMPro.TMP_CharacterInfo[])]");
					object obj34 = (nint)0 + (nint)3;
					object obj35 = obj34 * 2;
					object obj36 = obj34 + obj35;
					object obj37 = obj36 * 4;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v215 @ rcx_v9+64+v193 @ rdx_v8 (TMPro.TMP_CharacterInfo[])]");
					object obj38 = (nint)0 + (nint)3;
					object obj39 = obj38 * 2;
					object obj40 = obj38 + obj39;
					object obj41 = obj40 * 4;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v121 @ r15_v6 (TMPro.TMP_MeshInfo[])+30+v217 @ rcx_v14*8]");
					object obj42 = 0 + obj41;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v196 @ rdx_v13+20+v125 @ rbp_v7 (TMPro.TMP_MeshInfo)]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v196 @ rdx_v13+28+v125 @ rbp_v7 (TMPro.TMP_MeshInfo)]");
					_ = 0;
					TMP_TextInfo textInfo5 = m_TextMeshPro.textInfo;
					TMP_MeshInfo[] meshInfo2 = textInfo5.meshInfo;
					TMP_MeshInfo[] cachedMeshInfoVertexData2 = m_cachedMeshInfoVertexData;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1788 @ rcx_v7+50+v133 @ rdi_v6 (TMPro.TMP_CharacterInfo[])]");
					object obj43 = (nint)0 * (nint)4;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1788 @ rcx_v7+50+v133 @ rdi_v6 (TMPro.TMP_CharacterInfo[])]");
					object obj44 = 0 + obj43;
					object obj45 = obj44 + obj44;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v110 @ r8_v5 (TMPro.TMP_MeshInfo[])+58+v220 @ rcx_v22*8]");
					TMP_MeshInfo tMP_MeshInfo2 = (TMP_MeshInfo)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1788 @ rcx_v7+50+v133 @ rdi_v6 (TMPro.TMP_CharacterInfo[])]");
					object obj46 = (nint)0 * (nint)4;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1788 @ rcx_v7+50+v133 @ rdi_v6 (TMPro.TMP_CharacterInfo[])]");
					object obj47 = 0 + obj46;
					object obj48 = obj47 + obj47;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v198 @ rdx_v15 (TMPro.TMP_MeshInfo[])+58+v221 @ rcx_v24*8]");
					TMP_MeshInfo tMP_MeshInfo3 = (TMP_MeshInfo)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v199 @ rdx_v16 (TMPro.TMP_MeshInfo)+20+v753 @ rbx_v7*4]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v215 @ rcx_v9+64+v193 @ rdx_v8 (TMPro.TMP_CharacterInfo[])]");
					object obj49 = (nint)0 + (nint)1;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v215 @ rcx_v9+64+v193 @ rdx_v8 (TMPro.TMP_CharacterInfo[])]");
					object obj50 = (nint)0 + (nint)1;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v199 @ rdx_v16 (TMPro.TMP_MeshInfo)+20+v917 @ rax_v31*4]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v215 @ rcx_v9+64+v193 @ rdx_v8 (TMPro.TMP_CharacterInfo[])]");
					object obj51 = (nint)0 + (nint)2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v215 @ rcx_v9+64+v193 @ rdx_v8 (TMPro.TMP_CharacterInfo[])]");
					object obj52 = (nint)0 + (nint)2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v199 @ rdx_v16 (TMPro.TMP_MeshInfo)+20+v919 @ rax_v33*4]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v215 @ rcx_v9+64+v193 @ rdx_v8 (TMPro.TMP_CharacterInfo[])]");
					object obj53 = (nint)0 + (nint)3;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v215 @ rcx_v9+64+v193 @ rdx_v8 (TMPro.TMP_CharacterInfo[])]");
					object obj54 = (nint)0 + (nint)3;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v199 @ rdx_v16 (TMPro.TMP_MeshInfo)+20+v921 @ rax_v35*4]");
					_ = 0;
					TMP_MeshInfo[] cachedMeshInfoVertexData3 = m_cachedMeshInfoVertexData;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1788 @ rcx_v7+50+v133 @ rdi_v6 (TMPro.TMP_CharacterInfo[])]");
					object obj55 = (nint)0 * (nint)4;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1788 @ rcx_v7+50+v133 @ rdi_v6 (TMPro.TMP_CharacterInfo[])]");
					object obj56 = 0 + obj55;
					object obj57 = obj56 + obj56;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v104 @ rsi_v6 (TMPro.TMP_MeshInfo[])+48+v1814 @ rcx_v29*8]");
					TMP_MeshInfo tMP_MeshInfo4 = (TMP_MeshInfo)0;
					TMP_TextInfo textInfo6 = m_TextMeshPro.textInfo;
					TMP_MeshInfo[] meshInfo3 = textInfo6.meshInfo;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1788 @ rcx_v7+50+v133 @ rdi_v6 (TMPro.TMP_CharacterInfo[])]");
					object obj58 = (nint)0 * (nint)4;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1788 @ rcx_v7+50+v133 @ rdi_v6 (TMPro.TMP_CharacterInfo[])]");
					object obj59 = 0 + obj58;
					object obj60 = obj59 + obj59;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v201 @ rdx_v18 (TMPro.TMP_MeshInfo[])+48+v224 @ rcx_v32*8]");
					TMP_MeshInfo tMP_MeshInfo5 = (TMP_MeshInfo)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v215 @ rcx_v9+64+v193 @ rdx_v8 (TMPro.TMP_CharacterInfo[])]");
					object obj61 = (nint)0 + (nint)2;
					object obj62 = obj61 + obj61;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v215 @ rcx_v9+64+v193 @ rdx_v8 (TMPro.TMP_CharacterInfo[])]");
					object obj63 = (nint)0 + (nint)2;
					object obj64 = obj63 + obj63;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v105 @ rsi_v7 (TMPro.TMP_MeshInfo)+v225 @ rcx_v34*8]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v215 @ rcx_v9+64+v193 @ rdx_v8 (TMPro.TMP_CharacterInfo[])]");
					object obj65 = (nint)0 + (nint)1;
					object obj66 = obj65 + 2;
					object obj67 = obj66 + obj66;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v215 @ rcx_v9+64+v193 @ rdx_v8 (TMPro.TMP_CharacterInfo[])]");
					object obj68 = (nint)0 + (nint)1;
					object obj69 = obj68 + 2;
					object obj70 = obj69 + obj69;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v105 @ rsi_v7 (TMPro.TMP_MeshInfo)+v970 @ rcx_v36*8]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v215 @ rcx_v9+64+v193 @ rdx_v8 (TMPro.TMP_CharacterInfo[])]");
					object obj71 = (nint)0 + (nint)2;
					object obj72 = obj71 + 2;
					object obj73 = obj72 + obj72;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v215 @ rcx_v9+64+v193 @ rdx_v8 (TMPro.TMP_CharacterInfo[])]");
					object obj74 = (nint)0 + (nint)2;
					object obj75 = obj74 + 2;
					object obj76 = obj75 + obj75;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v105 @ rsi_v7 (TMPro.TMP_MeshInfo)+v971 @ rcx_v38*8]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v215 @ rcx_v9+64+v193 @ rdx_v8 (TMPro.TMP_CharacterInfo[])]");
					object obj77 = (nint)0 + (nint)3;
					object obj78 = obj77 + 2;
					object obj79 = obj78 + obj78;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v215 @ rcx_v9+64+v193 @ rdx_v8 (TMPro.TMP_CharacterInfo[])]");
					object obj80 = (nint)0 + (nint)3;
					object obj81 = obj80 + 2;
					object obj82 = obj81 + obj81;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v105 @ rsi_v7 (TMPro.TMP_MeshInfo)+v226 @ rcx_v40*8]");
					_ = 0;
					TMP_MeshInfo[] cachedMeshInfoVertexData4 = m_cachedMeshInfoVertexData;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1788 @ rcx_v7+50+v133 @ rdi_v6 (TMPro.TMP_CharacterInfo[])]");
					object obj83 = (nint)0 + (nint)1;
					object obj84 = obj83 * 4;
					object obj85 = obj83 + obj84;
					object obj86 = obj85 + obj85;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v106 @ rsi_v8 (TMPro.TMP_MeshInfo[])+v177 @ rax_v54*8]");
					TMP_MeshInfo tMP_MeshInfo6 = (TMP_MeshInfo)0;
					TMP_TextInfo textInfo7 = m_TextMeshPro.textInfo;
					TMP_MeshInfo[] meshInfo4 = textInfo7.meshInfo;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1788 @ rcx_v7+50+v133 @ rdi_v6 (TMPro.TMP_CharacterInfo[])]");
					object obj87 = (nint)0 + (nint)1;
					object obj88 = obj87 * 4;
					object obj89 = obj87 + obj88;
					object obj90 = obj89 + obj89;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v228 @ rcx_v42 (TMPro.TMP_MeshInfo[])+v179 @ rax_v58*8]");
					TMP_MeshInfo tMP_MeshInfo7 = (TMP_MeshInfo)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v215 @ rcx_v9+64+v193 @ rdx_v8 (TMPro.TMP_CharacterInfo[])]");
					object obj91 = (nint)0 + (nint)1;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v107 @ rsi_v9 (TMPro.TMP_MeshInfo)+20+v753 @ rbx_v7*8]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v107 @ rsi_v9 (TMPro.TMP_MeshInfo)+24+v753 @ rbx_v7*8]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v215 @ rcx_v9+64+v193 @ rdx_v8 (TMPro.TMP_CharacterInfo[])]");
					object obj92 = (nint)0 + (nint)1;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v107 @ rsi_v9 (TMPro.TMP_MeshInfo)+20+v928 @ rax_v59*8]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v107 @ rsi_v9 (TMPro.TMP_MeshInfo)+24+v928 @ rax_v59*8]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v215 @ rcx_v9+64+v193 @ rdx_v8 (TMPro.TMP_CharacterInfo[])]");
					object obj93 = (nint)0 + (nint)2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v215 @ rcx_v9+64+v193 @ rdx_v8 (TMPro.TMP_CharacterInfo[])]");
					object obj94 = (nint)0 + (nint)2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v107 @ rsi_v9 (TMPro.TMP_MeshInfo)+20+v930 @ rax_v61*8]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v107 @ rsi_v9 (TMPro.TMP_MeshInfo)+24+v930 @ rax_v61*8]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v215 @ rcx_v9+64+v193 @ rdx_v8 (TMPro.TMP_CharacterInfo[])]");
					object obj95 = (nint)0 + (nint)3;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v215 @ rcx_v9+64+v193 @ rdx_v8 (TMPro.TMP_CharacterInfo[])]");
					object obj96 = (nint)0 + (nint)3;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v107 @ rsi_v9 (TMPro.TMP_MeshInfo)+20+v932 @ rax_v63*8]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v107 @ rsi_v9 (TMPro.TMP_MeshInfo)+24+v932 @ rax_v63*8]");
					_ = 0;
					object obj97 = (object)tMP_MeshInfo.normals >> 31;
					object obj98 = obj97 & 3;
					object obj99 = (object)tMP_MeshInfo.normals + obj98;
					object obj100 = obj99 >> 2;
					object obj101 = obj100 * 4;
					object obj102 = obj101 - 4;
					object obj103 = obj101 * 2;
					object obj104 = obj101 + obj103;
					object obj105 = obj104 * 4;
					object obj106 = obj101 * 2;
					object obj107 = obj101 + obj106;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v962 @ rdx_v23+FFFFFFF0+v125 @ rbp_v7 (TMPro.TMP_MeshInfo)]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v962 @ rdx_v23+FFFFFFF8+v125 @ rbp_v7 (TMPro.TMP_MeshInfo)]");
					_ = 0;
					object obj108 = obj101 + -3;
					object obj109 = obj108 * 2;
					object obj110 = obj108 + obj109;
					object obj111 = obj110 * 4;
					object obj112 = obj101 + -3;
					object obj113 = obj112 * 2;
					object obj114 = obj112 + obj113;
					object obj115 = obj114 * 4;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v121 @ r15_v6 (TMPro.TMP_MeshInfo[])+30+v217 @ rcx_v14*8]");
					object obj116 = 0 + obj115;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v963 @ rdx_v24+20+v125 @ rbp_v7 (TMPro.TMP_MeshInfo)]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v963 @ rdx_v24+28+v125 @ rbp_v7 (TMPro.TMP_MeshInfo)]");
					_ = 0;
					object obj117 = obj101 + -2;
					object obj118 = obj117 * 2;
					object obj119 = obj117 + obj118;
					object obj120 = obj119 * 4;
					object obj121 = obj101 + -2;
					object obj122 = obj121 * 2;
					object obj123 = obj121 + obj122;
					object obj124 = obj123 * 4;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v121 @ r15_v6 (TMPro.TMP_MeshInfo[])+30+v217 @ rcx_v14*8]");
					object obj125 = 0 + obj124;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v964 @ rdx_v25+20+v125 @ rbp_v7 (TMPro.TMP_MeshInfo)]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v964 @ rdx_v25+28+v125 @ rbp_v7 (TMPro.TMP_MeshInfo)]");
					_ = 0;
					object obj126 = obj101 - 1;
					object obj127 = obj126 * 2;
					object obj128 = obj126 + obj127;
					object obj129 = obj128 * 4;
					object obj130 = obj101 - 1;
					object obj131 = obj130 * 2;
					object obj132 = obj130 + obj131;
					object obj133 = obj132 * 4;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v121 @ r15_v6 (TMPro.TMP_MeshInfo[])+30+v217 @ rcx_v14*8]");
					object obj134 = 0 + obj133;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v204 @ rdx_v26+20+v125 @ rbp_v7 (TMPro.TMP_MeshInfo)]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v204 @ rdx_v26+28+v125 @ rbp_v7 (TMPro.TMP_MeshInfo)]");
					_ = 0;
					TMP_MeshInfo[] cachedMeshInfoVertexData5 = m_cachedMeshInfoVertexData;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1788 @ rcx_v7+50+v133 @ rdi_v6 (TMPro.TMP_CharacterInfo[])]");
					object obj135 = (nint)0 * (nint)4;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1788 @ rcx_v7+50+v133 @ rdi_v6 (TMPro.TMP_CharacterInfo[])]");
					object obj136 = 0 + obj135;
					object obj137 = obj136 + obj136;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v126 @ rbp_v8 (TMPro.TMP_MeshInfo[])+58+v1861 @ rcx_v50*8]");
					TMP_MeshInfo tMP_MeshInfo8 = (TMP_MeshInfo)0;
					TMP_TextInfo textInfo8 = m_TextMeshPro.textInfo;
					TMP_MeshInfo[] meshInfo5 = textInfo8.meshInfo;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1788 @ rcx_v7+50+v133 @ rdi_v6 (TMPro.TMP_CharacterInfo[])]");
					object obj138 = (nint)0 * (nint)4;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1788 @ rcx_v7+50+v133 @ rdi_v6 (TMPro.TMP_CharacterInfo[])]");
					object obj139 = 0 + obj138;
					object obj140 = obj139 + obj139;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v206 @ rdx_v28 (TMPro.TMP_MeshInfo[])+58+v232 @ rcx_v53*8]");
					TMP_MeshInfo tMP_MeshInfo9 = (TMP_MeshInfo)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v127 @ rbp_v9 (TMPro.TMP_MeshInfo)+10+v108 @ rsi_v10*4]");
					_ = 0;
					object obj141 = obj101 + -3;
					object obj142 = obj101 + -3;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v127 @ rbp_v9 (TMPro.TMP_MeshInfo)+20+v943 @ rax_v96*4]");
					_ = 0;
					object obj143 = obj101 + -2;
					object obj144 = obj101 + -2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v127 @ rbp_v9 (TMPro.TMP_MeshInfo)+20+v945 @ rax_v99*4]");
					_ = 0;
					object obj145 = obj102 + 3;
					object obj146 = obj102 + 3;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v127 @ rbp_v9 (TMPro.TMP_MeshInfo)+20+v947 @ rax_v102*4]");
					_ = 0;
					TMP_MeshInfo[] cachedMeshInfoVertexData6 = m_cachedMeshInfoVertexData;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1788 @ rcx_v7+50+v133 @ rdi_v6 (TMPro.TMP_CharacterInfo[])]");
					object obj147 = (nint)0 * (nint)4;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1788 @ rcx_v7+50+v133 @ rdi_v6 (TMPro.TMP_CharacterInfo[])]");
					object obj148 = 0 + obj147;
					object obj149 = obj148 + obj148;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v128 @ rbp_v10 (TMPro.TMP_MeshInfo[])+48+v1871 @ rcx_v62*8]");
					TMP_MeshInfo tMP_MeshInfo10 = (TMP_MeshInfo)0;
					TMP_TextInfo textInfo9 = m_TextMeshPro.textInfo;
					TMP_MeshInfo[] meshInfo6 = textInfo9.meshInfo;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1788 @ rcx_v7+50+v133 @ rdi_v6 (TMPro.TMP_CharacterInfo[])]");
					object obj150 = (nint)0 * (nint)4;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1788 @ rcx_v7+50+v133 @ rdi_v6 (TMPro.TMP_CharacterInfo[])]");
					object obj151 = 0 + obj150;
					object obj152 = obj151 + obj151;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v209 @ rdx_v31 (TMPro.TMP_MeshInfo[])+48+v235 @ rcx_v65*8]");
					TMP_MeshInfo tMP_MeshInfo11 = (TMP_MeshInfo)0;
					object obj153 = obj101 - 2;
					object obj154 = obj153 + obj153;
					object obj155 = obj101 - 2;
					object obj156 = obj155 + obj155;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v129 @ rbp_v11 (TMPro.TMP_MeshInfo)+v236 @ rcx_v68*8]");
					_ = 0;
					object obj157 = obj102 + 1;
					object obj158 = obj157 + 2;
					object obj159 = obj158 + obj158;
					object obj160 = obj102 + 1;
					object obj161 = obj160 + 2;
					object obj162 = obj161 + obj161;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v129 @ rbp_v11 (TMPro.TMP_MeshInfo)+v979 @ rcx_v70*8]");
					_ = 0;
					object obj163 = obj102 + 2;
					object obj164 = obj163 + 2;
					object obj165 = obj102 + 2;
					object obj166 = obj164 + obj164;
					object obj167 = obj165 + 2;
					object obj168 = obj167 + obj167;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v129 @ rbp_v11 (TMPro.TMP_MeshInfo)+v980 @ rcx_v72*8]");
					_ = 0;
					object obj169 = obj102 + 3;
					object obj170 = obj169 + 2;
					object obj171 = obj102 + 3;
					object obj172 = obj170 + obj170;
					object obj173 = obj171 + 2;
					object obj174 = obj173 + obj173;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v129 @ rbp_v11 (TMPro.TMP_MeshInfo)+v237 @ rcx_v74*8]");
					_ = 0;
					TMP_MeshInfo[] cachedMeshInfoVertexData7 = m_cachedMeshInfoVertexData;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1788 @ rcx_v7+50+v133 @ rdi_v6 (TMPro.TMP_CharacterInfo[])]");
					object obj175 = (nint)0 + (nint)1;
					object obj176 = obj175 * 4;
					object obj177 = obj175 + obj176;
					object obj178 = obj177 + obj177;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v130 @ rbp_v12 (TMPro.TMP_MeshInfo[])+v185 @ rax_v128*8]");
					TMP_MeshInfo tMP_MeshInfo12 = (TMP_MeshInfo)0;
					TMP_TextInfo textInfo10 = m_TextMeshPro.textInfo;
					TMP_MeshInfo[] meshInfo7 = textInfo10.meshInfo;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1788 @ rcx_v7+50+v133 @ rdi_v6 (TMPro.TMP_CharacterInfo[])]");
					object obj179 = (nint)0 + (nint)1;
					object obj180 = obj179 * 4;
					object obj181 = obj179 + obj180;
					object obj182 = obj181 + obj181;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v239 @ rcx_v76 (TMPro.TMP_MeshInfo[])+v187 @ rax_v132*8]");
					TMP_MeshInfo tMP_MeshInfo13 = (TMP_MeshInfo)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v131 @ rbp_v13 (TMPro.TMP_MeshInfo)+v108 @ rsi_v10*8]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v131 @ rbp_v13 (TMPro.TMP_MeshInfo)+4+v108 @ rsi_v10*8]");
					_ = 0;
					object obj183 = obj102 + 1;
					object obj184 = obj102 + 1;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v131 @ rbp_v13 (TMPro.TMP_MeshInfo)+20+v954 @ rax_v136*8]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v131 @ rbp_v13 (TMPro.TMP_MeshInfo)+24+v954 @ rax_v136*8]");
					_ = 0;
					object obj185 = obj102 + 2;
					object obj186 = obj102 + 2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v131 @ rbp_v13 (TMPro.TMP_MeshInfo)+20+v956 @ rax_v140*8]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v131 @ rbp_v13 (TMPro.TMP_MeshInfo)+24+v956 @ rax_v140*8]");
					_ = 0;
					object obj187 = obj102 + 3;
					object obj188 = obj102 + 3;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v131 @ rbp_v13 (TMPro.TMP_MeshInfo)+20+v958 @ rax_v144*8]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v131 @ rbp_v13 (TMPro.TMP_MeshInfo)+24+v958 @ rax_v144*8]");
					_ = 0;
					m_TextMeshPro.UpdateVertexData(TMP_VertexDataUpdateFlags.All);
				}
			}
		}

		public TMP_TextSelector_B()
		{
			//IL_001a: Expected I4, but got I8
		}
	}
}
