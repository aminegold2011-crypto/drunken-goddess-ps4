using System;

namespace TMPro
{
	// Reconstructed from recovered Assembly-CSharp.dll IL (RVA 0xbbaf0..0xbbb8b).
	// Stock TextMesh Pro digit validator: accepts '0'..'9', appends to text, advances pos.
	// Cpp2IL lost the char.ToString()/String.Concat operand and the return ch local
	// (native call @18124A430 and empty-stack warning); restored the stock body that the
	// remaining IL checks (ch - 48 > 9 -> '\0', text.Concat, pos + 1) match.
	[Serializable]
	public class TMP_DigitValidator : TMP_InputValidator
	{
		public override char Validate(ref string text, ref int pos, char ch)
		{
			if (ch >= '0' && ch <= '9')
			{
				text += ch;
				pos += 1;
				return ch;
			}
			return '\0';
		}
	}
}
