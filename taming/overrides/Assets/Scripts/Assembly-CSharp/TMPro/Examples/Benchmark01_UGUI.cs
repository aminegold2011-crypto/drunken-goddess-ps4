using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using UnityEngine;
using UnityEngine.UI;

namespace TMPro.Examples
{
	public class Benchmark01_UGUI : MonoBehaviour
	{
		[CompilerGenerated]
		private sealed class _003CStart_003Ed__10 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public Benchmark01_UGUI _003C_003E4__this;

			private int _003Ci_003E5__2;

			object IEnumerator<object>.Current
			{
				[DebuggerHidden]
				get
				{
					return _003C_003E2__current;
				}
			}

			object IEnumerator.Current
			{
				[DebuggerHidden]
				get
				{
					return _003C_003E2__current;
				}
			}

			[DebuggerHidden]
			public _003CStart_003Ed__10(int _003C_003E1__state)
			{
				((IDisposable)this).Dispose();
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private bool MoveNext()
			{
				int num = _003C_003E1__state;
				if (num != 0)
				{
					if (num != 1)
					{
						return false;
					}
					_003C_003E1__state = -1;
					_003Ci_003E5__2++;
				}
				else
				{
					_003C_003E1__state = -1;
					if (_003C_003E4__this.BenchmarkType == 0)
					{
						_003C_003E4__this.m_textMeshPro = _003C_003E4__this.gameObject.AddComponent<TextMeshProUGUI>();
						if (_003C_003E4__this.TMProFont != null)
						{
							_003C_003E4__this.m_textMeshPro.font = _003C_003E4__this.TMProFont;
						}
						_003C_003E4__this.m_textMeshPro.fontSize = 48f;
						_003C_003E4__this.m_textMeshPro.alignment = TextAlignmentOptions.Center;
						_003C_003E4__this.m_textMeshPro.extraPadding = true;
						// HYPOTHESIS: Cpp2IL dropped the stores to m_material01/m_material02
						// (the property/Resources.Load results remain in the IL and are popped).
						_003C_003E4__this.m_material01 = _003C_003E4__this.m_textMeshPro.font.material;
						_003C_003E4__this.m_material02 = Resources.Load<Material>("Fonts & Materials/LiberationSans SDF - BEVEL");
					}
					else if (_003C_003E4__this.BenchmarkType == 1)
					{
						// HYPOTHESIS: Cpp2IL dropped the store of AddComponent<Text>() to m_textMesh;
						// the IL reads field +48 (m_textMesh) for the following font/fontSize/alignment calls.
						_003C_003E4__this.m_textMesh = _003C_003E4__this.gameObject.AddComponent<Text>();
						if (_003C_003E4__this.TextMeshFont != null)
						{
							_003C_003E4__this.m_textMesh.font = _003C_003E4__this.TextMeshFont;
						}
						_003C_003E4__this.m_textMesh.fontSize = 48;
						_003C_003E4__this.m_textMesh.alignment = TextAnchor.MiddleCenter;
					}
					_003Ci_003E5__2 = 0;
				}
				if (_003Ci_003E5__2 <= 1000000)
				{
					if (_003C_003E4__this.BenchmarkType == 0)
					{
						_003C_003E4__this.m_textMeshPro.text = label01 + (_003Ci_003E5__2 % 1000).ToString();
						if (_003Ci_003E5__2 % 1000 == 999)
						{
							if (_003C_003E4__this.m_textMeshPro.fontSharedMaterial == _003C_003E4__this.m_material01)
							{
								_003C_003E4__this.m_textMeshPro.fontSharedMaterial = _003C_003E4__this.m_material02;
							}
							else
							{
								_003C_003E4__this.m_textMeshPro.fontSharedMaterial = _003C_003E4__this.m_material01;
							}
						}
					}
					else if (_003C_003E4__this.BenchmarkType == 1)
					{
						_003C_003E4__this.m_textMesh.text = label02 + (_003Ci_003E5__2 % 1000).ToString();
					}
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				_003C_003E2__current = null;
				_003C_003E1__state = 2;
				return true;
			}

			bool IEnumerator.MoveNext()
			{
				return MoveNext();
			}

			[DebuggerHidden]
			void IEnumerator.Reset()
			{
				throw new NotSupportedException();
			}
		}

		public int BenchmarkType;

		public Canvas canvas;

		public TMP_FontAsset TMProFont;

		public Font TextMeshFont;

		private TextMeshProUGUI m_textMeshPro;

		private Text m_textMesh;

		private const string label01 = "The <#0050FF>count is: </color>";

		private const string label02 = "The <color=#0050FF>count is: </color>";

		private Material m_material01;

		private Material m_material02;

		[IteratorStateMachine(typeof(_003CStart_003Ed__10))]
		private IEnumerator Start()
		{
			_003CStart_003Ed__10 obj = new _003CStart_003Ed__10(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}
	}
}
