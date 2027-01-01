using UnityEngine;

// tam13 helper override (agent-11). Reconstructed from the recovered Assembly-CSharp.dll
// (SHA-256 7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9, Cpp2IL-lifted IL):
//   Benchmark04::Start (RVA 0xbd324) and .ctor (0xbd620).
// The lifted IL keeps the complete control flow: the for loop over
// MinPointSize..MaxPointSize step Steps, the SpawnType == 0 branch, the
// lineHeight > orthoSize * 2 early return, the GameObject/TextMeshPro setup and
// lineHeight += i. The game's example is TextMesh Pro's public Benchmark04 sample,
// so the operands that the lifter folded to constant 0 / uninitialized locals
// (ratio, orthoSize position math, pivot Vector2(0, 0.5f), the 30f / 0.00001f
// literals elsewhere, Color32(255,255,255,255)) are restored from that upstream
// sample and cross-checked against the surviving IL call sequence and constants
// (Camera::set_orthographicSize, Transform::set_position, RectTransform::set_pivot,
// TMP_Text::set_textWrappingMode(NoWrap), set_extraPadding, set_isOrthographic,
// set_fontSize, set_text, Color32 conversion; lineHeight compare/add).
// HYPOTHESIS: orthoSize = Camera.main.orthographicSize = Screen.height / 2 (lifted
// integer-divide lowering Screen.height / 2); position y = orthoSize * 0.975f - lineHeight
// and x = ratio * -orthoSize * 0.975f where ratio = (float)Screen.width / Screen.height
// (width/height locals are loaded in IL but the division was folded away).
namespace TMPro.Examples
{
	public class Benchmark04 : MonoBehaviour
	{
		public int SpawnType;

		public int MinPointSize = 12;

		public int MaxPointSize = 64;

		public int Steps = 4;

		private Transform m_Transform;

		private void Start()
		{
			m_Transform = base.transform;
			float lineHeight = 0f;
			float orthoSize = (Camera.main.orthographicSize = (float)Screen.height / 2f);
			float ratio = (float)Screen.width / (float)Screen.height;
			for (int i = MinPointSize; i <= MaxPointSize; i += Steps)
			{
				if (SpawnType != 0)
				{
					continue;
				}
				GameObject gameObject = new GameObject("Text - " + i + " Pts");
				if (lineHeight > orthoSize * 2f)
				{
					return;
				}
				gameObject.transform.position = m_Transform.position + new Vector3(ratio * -orthoSize * 0.975f, orthoSize * 0.975f - lineHeight, 0f);
				TextMeshPro textMeshPro = gameObject.AddComponent<TextMeshPro>();
				textMeshPro.rectTransform.pivot = new Vector2(0f, 0.5f);
				textMeshPro.textWrappingMode = TextWrappingModes.NoWrap;
				textMeshPro.extraPadding = true;
				textMeshPro.isOrthographic = true;
				textMeshPro.fontSize = i;
				textMeshPro.text = i + " pts - Lorem ipsum dolor sit...";
				textMeshPro.color = new Color32(byte.MaxValue, byte.MaxValue, byte.MaxValue, byte.MaxValue);
				lineHeight += (float)i;
			}
		}
	}
}
