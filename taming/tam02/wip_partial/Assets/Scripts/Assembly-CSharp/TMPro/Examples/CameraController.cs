using System;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;

namespace TMPro.Examples
{
	public class CameraController : MonoBehaviour
	{
		public enum CameraModes
		{
			Follow = 0,
			Isometric = 1,
			Free = 2
		}

		private Transform cameraTransform;

		private Transform dummyTarget;

		public Transform CameraTarget;

		public float FollowDistance = 30f;

		public float MaxFollowDistance = 100f;

		public float MinFollowDistance = 2f;

		public float ElevationAngle = 30f;

		public float MaxElevationAngle = 85f;

		public float MinElevationAngle;

		public float OrbitalAngle;

		public CameraModes CameraMode;

		public bool MovementSmoothing = true;

		public bool RotationSmoothing;

		private bool previousSmoothing;

		public float MovementSmoothingValue = 25f;

		public float RotationSmoothingValue = 5f;

		public float MoveSensitivity = 2f;

		private Vector3 currentVelocity;

		private Vector3 desiredPosition;

		private float mouseX;

		private float mouseY;

		private Vector3 moveVector;

		private float mouseWheel;

		private const string event_SmoothingValue = "Slider - Smoothing Value";

		private const string event_FollowDistance = "Slider - Camera Zoom";

		private void Awake()
		{
			//IL_0017: Expected I4, but got I8
			int vSyncCount = QualitySettings.vSyncCount;
			int targetFrameRate = (int)((vSyncCount > 0) ? 60 : 4294967295L);
			Application.targetFrameRate = targetFrameRate;
			RuntimePlatform platform = Application.platform;
			if (platform != RuntimePlatform.IPhonePlayer)
			{
				RuntimePlatform platform2 = Application.platform;
				if (platform2 != RuntimePlatform.Android)
				{
					goto IL_0092;
				}
			}
			Input.simulateMouseWithTouches = false;
			goto IL_0092;
			IL_0092:
			Transform transform = base.transform;
			cameraTransform = transform;
			previousSmoothing = MovementSmoothing;
		}

		private void Start()
		{
			if (CameraTarget == null)
			{
				GameObject gameObject = new GameObject("Camera Target");
				Transform transform = gameObject.transform;
				dummyTarget = transform;
				CameraTarget = dummyTarget;
			}
		}

		private unsafe void LateUpdate()
		{
			//IL_0008: Expected Obj, but got Ref
			//IL_0191: Expected VT, but got Ref
			//IL_01bc: Expected VT, but got Ref
			//IL_01ce: Unknown result type (might be due to invalid IL or missing references)
			//IL_01d3: Expected Obj, but got Unknown
			//IL_01e1: Expected VT, but got Ref
			//IL_009e: Expected VT, but got Ref
			//IL_0282: Unknown result type (might be due to invalid IL or missing references)
			//IL_0287: Expected Ref, but got Unknown
			//IL_0295: Expected VT, but got Ref
			//IL_02a3: Expected VT, but got Ref
			//IL_0247: Expected F4, but got I
			//IL_0251: Expected F4, but got VT
			//IL_00c9: Expected VT, but got Ref
			//IL_00db: Unknown result type (might be due to invalid IL or missing references)
			//IL_00e0: Expected Obj, but got Unknown
			//IL_00ee: Expected VT, but got Ref
			//IL_04b2: Expected VT, but got Ref
			//IL_0126: Expected VT, but got Ref
			//IL_0398: Expected VT, but got Ref
			//IL_03f0: Expected VT, but got Ref
			//IL_03fe: Expected VT, but got Ref
			//IL_0426: Expected VT, but got Ref
			object obj2 = default;
			object obj = (object)(&obj2);
			GetPlayerInput();
			if (!(CameraTarget != null))
			{
				return;
			}
			Vector3 vector3;
			Vector3 vector4;
			Vector3 vector5 = default;
			float z;
			if (CameraMode != CameraModes.Isometric)
			{
				if (CameraMode != CameraModes.Follow)
				{
					goto IL_0450;
				}
				Vector3 position = CameraTarget.position;
				_ = position.x;
				Vector3 euler = (Vector3)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 41));
				_ = 0;
				Quaternion quaternion = Quaternion.Euler(euler);
				Vector3 vector = (Vector3)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 41));
				float followDistance = FollowDistance;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44D70]");
				object obj3 = followDistance ^ 0;
				Quaternion quaternion2 = (Quaternion)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 7));
				_ = quaternion.x;
				Vector3 vector2 = quaternion2 * vector;
				Vector3 direction = (Vector3)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 41));
				_ = vector2.x;
				_ = vector2.z;
				vector3 = CameraTarget.TransformDirection(direction);
				float x = vector3.x;
				vector4 = vector5;
				z = position.z;
			}
			else
			{
				Vector3 position2 = CameraTarget.position;
				Vector3 euler2 = (Vector3)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 25));
				_ = 0;
				Quaternion quaternion3 = Quaternion.Euler(euler2);
				Vector3 vector6 = (Vector3)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 25));
				float followDistance2 = FollowDistance;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44D70]");
				object obj4 = followDistance2 ^ 0;
				Quaternion quaternion4 = (Quaternion)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 7));
				_ = quaternion3.x;
				vector3 = quaternion4 * vector6;
				_ = position2.x;
				float x = vector3.x;
				vector4 = vector5;
				z = position2.z;
			}
			float num = z + vector3.z;
			desiredPosition = vector4;
			goto IL_0450;
			IL_0450:
			if (!MovementSmoothing)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (TMPro.Examples.CameraController)+7C]");
				float num2 = 0f;
				float num3 = (float)desiredPosition;
			}
			else
			{
				Vector3 position3 = cameraTransform.position;
				float fixedDeltaTime = Time.fixedDeltaTime;
				float deltaTime = Time.deltaTime;
				ref Vector3 reference = ref *(Vector3*)(this + 104);
				Vector3 target = (Vector3)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 25));
				Vector3 current = (Vector3)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 41));
				_ = desiredPosition;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (TMPro.Examples.CameraController)+7C]");
				_ = 0;
				_ = position3.x;
				_ = position3.z;
				float smoothTime = default;
				float maxSpeed = default;
				float deltaTime2 = default;
				Vector3 vector7 = Vector3.SmoothDamp(current, target, ref reference, smoothTime, maxSpeed, deltaTime2);
				float num3 = vector7.x;
				float num2 = vector7.z;
			}
			Vector3 position4 = (Vector3)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 25));
			cameraTransform.position = position4;
			if (!RotationSmoothing)
			{
				cameraTransform.LookAt(CameraTarget);
				return;
			}
			Quaternion rotation = cameraTransform.rotation;
			Vector3 position5 = CameraTarget.position;
			_ = position5.x;
			Vector3 position6 = cameraTransform.position;
			_ = position6.x;
			float num4 = position5.z - position6.z;
			Vector3 forward = (Vector3)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 25));
			Quaternion quaternion5 = Quaternion.LookRotation(forward);
			_ = rotation.x;
			_ = quaternion5.x;
			float deltaTime3 = Time.deltaTime;
			float t = deltaTime3 * RotationSmoothingValue;
			Quaternion b = (Quaternion)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 7));
			Quaternion a = (Quaternion)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 9));
			Quaternion quaternion6 = Quaternion.Lerp(a, b, t);
			Quaternion rotation2 = (Quaternion)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 7));
			_ = quaternion6.x;
			cameraTransform.rotation = rotation2;
		}

		private unsafe void GetPlayerInput()
		{
			//IL_0009: Unknown result type (might be due to invalid IL or missing references)
			//IL_000e: Expected Obj, but got Unknown
			//IL_0b28: Expected Obj, but got I4
			//IL_0d99: Expected I, but got Obj
			//IL_080c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0811: Expected Obj, but got Unknown
			//IL_081e: Expected Obj, but got I4
			//IL_0861: Unknown result type (might be due to invalid IL or missing references)
			//IL_0866: Expected Obj, but got Unknown
			//IL_050e: Expected VT, but got Ref
			//IL_0520: Unknown result type (might be due to invalid IL or missing references)
			//IL_0525: Expected Ref, but got Unknown
			//IL_053c: Expected VT, but got Ref
			//IL_08ba: Expected Obj, but got I
			//IL_08d7: Expected Obj, but got I
			//IL_08e0: Unknown result type (might be due to invalid IL or missing references)
			//IL_08e5: Expected Obj, but got Unknown
			//IL_08fd: Unknown result type (might be due to invalid IL or missing references)
			//IL_0902: Expected Obj, but got Unknown
			//IL_0351: Invalid comparison between I and F4
			//IL_0942: Expected Obj, but got I
			//IL_094b: Unknown result type (might be due to invalid IL or missing references)
			//IL_0950: Expected Obj, but got Unknown
			//IL_058e: Unknown result type (might be due to invalid IL or missing references)
			//IL_0593: Expected VT, but got Unknown
			//IL_059c: Expected Ref, but got VT
			//IL_097a: Invalid comparison between Obj and F4
			//IL_0376: Invalid comparison between F4 and I
			//IL_0730: Expected VT, but got F4
			//IL_0756: Unknown result type (might be due to invalid IL or missing references)
			//IL_075b: Expected F4, but got Unknown
			//IL_05cf: Unknown result type (might be due to invalid IL or missing references)
			//IL_05d4: Expected VT, but got Unknown
			//IL_05dd: Expected Ref, but got VT
			//IL_0c66: Invalid comparison between I and F4
			//IL_0997: Invalid comparison between F4 and Obj
			//IL_0774: Expected VT, but got Ref
			//IL_06af: Expected VT, but got Ref
			//IL_042e: Invalid comparison between F4 and I
			//IL_06d7: Expected VT, but got Ref
			object obj2 = default;
			object obj = obj2 - 328;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			obj = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			nint num = (nint)typeof(Vector3);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v67 @ rax_v5 (Il2CppClass<UnityEngine.Vector3>)+B8]");
			nint num2 = 0;
			moveVector = Vector3.zero;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v69 @ rcx_v3 (Il2CppStaticFields<UnityEngine.Vector3>)+8]");
			_ = 0;
			float axis = Input.GetAxis("Mouse ScrollWheel");
			mouseWheel = axis;
			int touchCount = Input.touchCount;
			if (!Input.GetKey(KeyCode.LeftShift) && !Input.GetKey(KeyCode.RightShift) && touchCount <= 0)
			{
				goto IL_0782;
			}
			float num3 = mouseWheel * 10f;
			mouseWheel = num3;
			if (Input.GetKeyDown(KeyCode.I))
			{
				CameraMode = CameraModes.Isometric;
			}
			if (Input.GetKeyDown(KeyCode.F))
			{
				CameraMode = CameraModes.Follow;
			}
			if (Input.GetKeyDown(KeyCode.S))
			{
				bool movementSmoothing = !MovementSmoothing;
				MovementSmoothing = movementSmoothing;
			}
			float num6;
			float minElevationAngle;
			if (Input.GetMouseButton(1))
			{
				float axis2 = Input.GetAxis("Mouse Y");
				mouseY = axis2;
				float num4 = (mouseX = Input.GetAxis("Mouse X"));
				if (mouseY > 0.01f || -0.01f > mouseY)
				{
					float num5 = mouseY * MoveSensitivity;
					minElevationAngle = MinElevationAngle;
					num6 = ElevationAngle - num5;
					if (!(MinElevationAngle > num6))
					{
						if (num6 > MaxElevationAngle)
						{
							num6 = MaxElevationAngle;
						}
					}
					else
					{
						num6 = MinElevationAngle;
					}
					ElevationAngle = num6;
				}
				if (num4 > 0.01f || -0.01f > num4)
				{
					float num7 = num4 * MoveSensitivity;
					float num8 = (OrbitalAngle = num7 + OrbitalAngle);
					if (num8 > 360f)
					{
						float orbitalAngle = num8 - 360f;
						OrbitalAngle = orbitalAngle;
					}
					if (0f > OrbitalAngle)
					{
						float orbitalAngle2 = OrbitalAngle + 360f;
						OrbitalAngle = orbitalAngle2;
					}
				}
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"jp near ptr 00000001805DAA9Ch\"");
			if ((float)touchCount == 1f)
			{
				Touch touch = Input.GetTouch(0);
				_ = touch.m_TapCount;
				_ = touch.m_maximumPossiblePressure;
				_ = touch.m_AzimuthAngle;
				Touch touch2 = default;
				TouchPhase phase = touch2.phase;
				if (phase == TouchPhase.Moved)
				{
					Touch touch3 = Input.GetTouch(0);
					_ = touch3.m_TapCount;
					_ = touch3.m_maximumPossiblePressure;
					_ = touch3.m_AzimuthAngle;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180DAB210");
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+154]");
					if (!(0f > 0.01f))
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+154]");
						if (!(-0.01f > 0f))
						{
							goto IL_0c55;
						}
					}
					num6 = MinElevationAngle;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+154]");
					float num9 = 0f * 0.1f;
					float num10 = ElevationAngle - num9;
					if (!(MinElevationAngle > num10))
					{
						if (num10 > MaxElevationAngle)
						{
							num10 = MaxElevationAngle;
						}
					}
					else
					{
						num10 = MinElevationAngle;
					}
					ElevationAngle = num10;
					goto IL_0c55;
				}
			}
			goto IL_0c2e;
			IL_0d4d:
			if (!(-0.01f > mouseWheel) && !(mouseWheel > 0.01f))
			{
				return;
			}
			float num11 = mouseWheel * 5f;
			float num12 = FollowDistance - num11;
			if (!(MinFollowDistance > num12))
			{
				if (num12 > MaxFollowDistance)
				{
					num12 = MaxFollowDistance;
				}
			}
			else
			{
				num12 = MinFollowDistance;
			}
			FollowDistance = num12;
			return;
			IL_0782:
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"jp near ptr 00000001805DAF95h\"");
			if ((float)touchCount != 2f)
			{
				goto IL_0d4d;
			}
			Touch touch4 = Input.GetTouch(0);
			_ = touch4.m_FingerId;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v300 @ rax_v11 (UnityEngine.Touch)+10]");
			_ = 0;
			_ = touch4.m_TapCount;
			_ = touch4.m_maximumPossiblePressure;
			_ = touch4.m_AzimuthAngle;
			Touch touch5 = Input.GetTouch(1);
			object obj3 = obj - 80;
			obj = touch5.m_FingerId;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v385 @ rax_v13 (UnityEngine.Touch)+10]");
			_ = 0;
			_ = touch5.m_TapCount;
			_ = touch5.m_maximumPossiblePressure;
			_ = touch5.m_AzimuthAngle;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181C28340");
			object obj4 = obj - 80;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180DAB210");
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181C28340");
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180DAB210");
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+150]");
			nint num13 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+160]");
			object obj5 = num13 - 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+154]");
			nint num14 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+164]");
			object obj6 = num14 - 0;
			object obj7 = obj + 336;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180521A80");
			object obj8 = obj - 80;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181C28340");
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181C28340");
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+154]");
			nint num15 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+164]");
			object obj9 = num15 - 0;
			object obj10 = obj + 336;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180521A80");
			object obj11 = obj5 - obj5;
			if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj11) <= System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)0.01f))
			{
				if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)(-0.01f)) <= System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj11))
				{
					goto IL_0d4d;
				}
			}
			float num16 = (float)obj11 * 0.25f;
			float num17 = MinFollowDistance;
			float num18 = num16 + FollowDistance;
			if (!(MinFollowDistance > num18))
			{
				num17 = MaxFollowDistance;
				if (!(num18 > MaxFollowDistance))
				{
					goto IL_0d6c;
				}
			}
			num18 = num17;
			goto IL_0d6c;
			IL_0c2e:
			float x = default;
			Vector3 origin = default;
			int num19;
			if (Input.GetMouseButton(0))
			{
				Camera main = Camera.main;
				Vector3 mousePosition = Input.mousePosition;
				Ray ray = main.ScreenPointToRay((Vector3)(&x));
				bool flag = Physics.Raycast((Ray)(&origin), out *(RaycastHit*)(obj + 80), 300f, 23552);
				bool flag2 = !flag;
				origin = ray.m_Origin;
				x = mousePosition.x;
				num19 = 23552;
				num6 = 300f;
				if (!flag2)
				{
					RaycastHit raycastHit = (RaycastHit)(obj + 80);
					Transform transform = ((RaycastHit*)raycastHit)->transform;
					if (transform != CameraTarget)
					{
						RaycastHit raycastHit2 = (RaycastHit)(obj + 80);
						Transform cameraTarget = ((RaycastHit*)raycastHit2)->transform;
						CameraTarget = cameraTarget;
						MovementSmoothing = previousSmoothing;
					}
					OrbitalAngle = 0f;
					origin = ray.m_Origin;
					x = mousePosition.x;
					num19 = 23552;
					num6 = 300f;
				}
			}
			if (!Input.GetMouseButton(2))
			{
				goto IL_0782;
			}
			if (dummyTarget != null)
			{
				if (!(dummyTarget != CameraTarget))
				{
					goto IL_0d18;
				}
			}
			else
			{
				GameObject gameObject = new GameObject("Camera Target");
				Transform transform2 = gameObject.transform;
				dummyTarget = transform2;
			}
			Vector3 position = CameraTarget.position;
			dummyTarget.position = (Vector3)(&x);
			Quaternion rotation = CameraTarget.rotation;
			dummyTarget.rotation = (Quaternion)(&origin);
			CameraTarget = dummyTarget;
			previousSmoothing = MovementSmoothing;
			MovementSmoothing = false;
			goto IL_0d18;
			IL_0d6c:
			FollowDistance = num18;
			goto IL_0d4d;
			IL_0d18:
			float axis3 = Input.GetAxis("Mouse Y");
			mouseY = axis3;
			float x2 = (mouseX = Input.GetAxis("Mouse X"));
			float z = default;
			Vector3 vector = cameraTransform.TransformDirection(x2, mouseY, z);
			moveVector = (Vector3)vector.x;
			minElevationAngle = vector.z ^ -0f;
			_ = vector.z;
			object obj12 = default;
			num6 = obj12 ^ -0f;
			dummyTarget.Translate((Vector3)(&x), Space.World);
			num19 = 0;
			goto IL_0782;
			IL_0c55:
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+150]");
			if (!(0f > 0.01f))
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+150]");
				bool flag3 = !(-0.01f > 0f);
				minElevationAngle = 0.1f;
				if (flag3)
				{
					goto IL_0c2e;
				}
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+150]");
			float num20 = 0f * 0.1f;
			float num21 = (OrbitalAngle = num20 + OrbitalAngle);
			if (num21 > 360f)
			{
				float orbitalAngle3 = num21 - 360f;
				OrbitalAngle = orbitalAngle3;
			}
			bool flag4 = !(0f > OrbitalAngle);
			minElevationAngle = 0.1f;
			if (!flag4)
			{
				float orbitalAngle4 = OrbitalAngle + 360f;
				OrbitalAngle = orbitalAngle4;
				minElevationAngle = 0.1f;
			}
			goto IL_0c2e;
		}

		public CameraController()
		{
			//IL_0076: Expected I, but got Obj
			nint num = (nint)typeof(Vector3);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v27 @ rax_v2 (Il2CppClass<UnityEngine.Vector3>)+B8]");
			nint num2 = 0;
			currentVelocity = Vector3.zero;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v29 @ rcx_v2 (Il2CppStaticFields<UnityEngine.Vector3>)+8]");
			_ = 0;
		}
	}
}
