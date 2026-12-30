using Cpp2ILInjected;
using UnityEngine;

namespace TMPro.Examples
{
	public class ObjectSpin : MonoBehaviour
	{
		public enum MotionType
		{
			Rotation = 0,
			SearchLight = 1,
			Translation = 2
		}

		public MotionType Motion;

		public Vector3 TranslationDistance;

		public float TranslationSpeed;

		public float SpinSpeed;

		public int RotationRange;

		private Transform m_transform;

		private float m_time;

		private Vector3 m_prevPOS;

		private Vector3 m_initial_Rotation;

		private Vector3 m_initial_Position;

		private Color32 m_lightColor;

		private unsafe void Awake()
		{
			//IL_001d: Expected VT, but got Ref
			//IL_002f: Expected VT, but got Ref
			//IL_0042: Expected VT, but got F4
			//IL_006f: Expected VT, but got F4
			//IL_00ef: Expected VT, but got Ref
			Transform transform = base.transform;
			m_transform = transform;
			Quaternion rotation = m_transform.rotation;
			float num = default;
			Vector3 vector = Quaternion.Internal_ToEulerRad((Quaternion)(&num));
			object obj = default;
			Vector3 vector2 = Quaternion.Internal_MakePositive((Vector3)(&obj));
			m_initial_Rotation = (Vector3)vector2.x;
			_ = vector2.z;
			Vector3 position = m_transform.position;
			m_initial_Position = (Vector3)position.x;
			_ = position.z;
			Light component = GetComponent<Light>();
			if (component != null)
			{
				Color color = component.color;
			}
			Color32 lightColor = (Color)(&num);
			m_lightColor = lightColor;
		}

		private unsafe void Update()
		{
			//IL_003e: Expected Obj, but got I4
			//IL_0171: Expected VT, but got Ref
			//IL_0189: Expected VT, but got Ref
			//IL_00f2: Expected VT, but got Ref
			//IL_0115: Expected VT, but got F4
			bool flag = Motion == MotionType.Rotation;
			if (!flag)
			{
				object obj = Motion - 1;
				Vector3 vector = default;
				if (!flag)
				{
					if ((nint)obj == 1)
					{
						float deltaTime = Time.deltaTime;
						float num = deltaTime * TranslationSpeed;
						float time = num + m_time;
						m_time = time;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B2F30");
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1560");
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1560");
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B2F30");
						m_transform.position = (Vector3)(&vector);
						Vector3 position = m_transform.position;
						m_prevPOS = (Vector3)position.x;
						_ = position.z;
					}
				}
				else
				{
					float deltaTime2 = Time.deltaTime;
					float num2 = deltaTime2 * SpinSpeed;
					float time2 = num2 + m_time;
					m_time = time2;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1560");
					Quaternion quaternion = Quaternion.Euler((Vector3)(&vector));
					m_transform.rotation = (Quaternion)(&vector);
				}
			}
			else
			{
				float deltaTime3 = Time.deltaTime;
				float yAngle = deltaTime3 * SpinSpeed;
				m_transform.Rotate(0f, yAngle, 0f);
			}
		}

		public ObjectSpin()
		{
			Vector3 translationDistance = default;
			TranslationDistance = translationDistance;
			_ = 0;
			TranslationSpeed = 1f;
			SpinSpeed = 5f;
			RotationRange = 15;
		}
	}
}
