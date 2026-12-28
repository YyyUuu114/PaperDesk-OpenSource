!(function(e, t) {
  "object" == typeof exports && "undefined" != typeof module ? t(exports) : "function" == typeof define && define.amd ? define(["exports"], t) : t((e = "undefined" != typeof globalThis ? globalThis : e || self).MathMLToLaTeX = {});
})(this, function(e) {
  "use strict";
  let t = null;
  const r = (e2) => {
    const r2 = t;
    return t = e2, r2;
  }, n = (e2) => {
    const r2 = null == t ? void 0 : t.get(e2);
    return void 0 !== r2 ? new a(r2) : new G(e2).toLatexConverter();
  };
  class a {
    constructor(e2) {
      this._latex = e2;
    }
    convert() {
      return this._latex;
    }
  }
  const o = (e2) => e2.replace(/\s+/g, " ");
  class i {
    constructor(e2, t2) {
      this._open = e2, this._close = t2;
    }
    wrap(e2) {
      return this._open + e2 + this._close;
    }
  }
  class s {
    constructor() {
      this._open = "{", this._close = "}";
    }
    wrap(e2) {
      return new i(this._open, this._close).wrap(e2);
    }
  }
  class l {
    constructor() {
      this._open = "\\left(", this._close = "\\right)";
    }
    wrap(e2) {
      return new i(this._open, this._close).wrap(e2);
    }
    wrapIfMoreThanOneChar(e2) {
      return e2.length <= 1 ? e2 : this.wrap(e2);
    }
  }
  const c = { _: "\\underline", "&#x23E1;": "\\underbrace", "&#x23E0;": "\\overbrace", "&#x23DF;": "\\underbrace", "&#x23DE;": "\\overbrace", "&#x23DD;": "\\underbrace", "&#x23DC;": "\\overbrace", "&#x23B5;": "\\underbrace", "&#x23B4;": "\\overbrace", "&#x20DC;": "\\square", "&#x20DB;": "\\square", "&#x2064;": "", "&#x2057;": "''''", "&#x203E;": "\\bar", "&#x2037;": "```", "&#x2036;": "``", "&#x2035;": "`", "&#x2034;": "'''", "&#x2033;": "''", "&#x201F;": "``", "&#x201E;": ",,", "&#x201B;": "`", "&#x201A;": ",", "&#x302;": "\\hat", "&#x2F7;": "\\sim", "&#x2DD;": "\\sim", "&#x2DC;": "\\sim", "&#x2DA;": "\\circ", "&#x2D9;": "\\cdot", "&#x2D8;": "", "&#x2CD;": "\\_", "&#x2CB;": "\u02CB", "&#x2CA;": "\u02CA", "&#x2C9;": "\u02C9", "&#x2C7;": "", "&#x2C6;": "\\hat", "&#xBA;": "o", "&#xB9;": "1", "&#xB8;": "\xB8", "&#xB4;": "\xB4", "&#xB3;": "3", "&#xB2;": "2", "&#xB0;": "\\circ", "&#xAF;": "\\bar", "&#xAA;": "a", "&#xA8;": "\\cdot\\cdot", "~": "\\sim", "`": "`", "^": "\\hat", "--": "--", "++": "++", "&amp;": "\\&", "&#x2061;": "", "&#x221C;": "\\sqrt[4]{}", "&#x221B;": "\\sqrt[3]{}", "&#x221A;": "\\sqrt{}", "&#x2146;": "d", "&#x2145;": "\\mathbb{D}", "?": "?", "@": "@", "//": "//", "!!": "!!", "!": "!", "&#x266F;": "\\#", "&#x266E;": "", "&#x266D;": "", "&#x2032;": "'", "&lt;>": "<>", "**": "\\star\\star", "&#x2207;": "\\nabla", "&#x2202;": "\\partial", "&#x2299;": "\\bigodot", "&#xAC;": "\\neg", "&#x2222;": "\\measuredangle", "&#x2221;": "\\measuredangle", "&#x2220;": "\\angle", "&#xF7;": "\\div", "/": "/", "&#x2216;": "\\backslash", "\\": "\\backslash", "%": "\\%", "&#x2297;": "\\bigotimes", "&#xB7;": "\\cdot", "&#x2A3F;": "\\coprod", "&#x2A2F;": "\\times", "&#x22C5;": "\\cdot", "&#x22A1;": "\\boxdot", "&#x22A0;": "\\boxtimes", "&#x2062;": "", "&#x2043;": "-", "&#x2022;": "\\cdot", "&#xD7;": "\\times", ".": ".", "*": "\\star", "&#x222A;": "\\cup", "&#x2229;": "\\cap", "&#x2210;": "\\coprod", "&#x220F;": "\\prod", "&#x2240;": "", "&#x2AFF;": "", "&#x2AFC;": "\\mid\\mid\\mid", "&#x2A09;": "\\times", "&#x2A08;": "", "&#x2A07;": "", "&#x2A06;": "\\sqcup", "&#x2A05;": "\\sqcap", "&#x2A02;": "\\otimes", "&#x2A00;": "\\odot", "&#x22C2;": "\\cap", "&#x22C1;": "\\vee", "&#x22C0;": "\\wedge", "&#x2A04;": "\\uplus", "&#x2A03;": "\\cup", "&#x22C3;": "\\cup", "&#x2A1C;": "\\underline{\\int}", "&#x2A1B;": "\\overline{\\int}", "&#x2A1A;": "\\int", "&#x2A19;": "\\int", "&#x2A18;": "\\int", "&#x2A17;": "\\int", "&#x2A16;": "\\oint", "&#x2A15;": "\\oint", "&#x2A14;": "\\int", "&#x2A13;": "\\int", "&#x2A12;": "\\int", "&#x2A11;": "\\int", "&#x2A10;": "\\int", "&#x2A0F;": "\\bcancel{\\int}", "&#x2A0E;": "", "&#x2A0D;": "\\hcancel{\\int}", "&#x2A0C;": "\\iiiint", "&#x2233;": "\\oint", "&#x2232;": "\\oint", "&#x2231;": "\\int", "&#x2230;": "\\oiint", "&#x222F;": "\\oiint", "&#x222E;": "\\oint", "&#x222B;": "\\int", "&#x2A01;": "\\oplus", "&#x2298;": "\\oslash", "&#x2296;": "\\ominus", "&#x2295;": "\\oplus", "&#x222D;": "\\iiint", "&#x222C;": "\\iint", "&#x2A0B;": "", "&#x2A0A;": "", "&#x2211;": "\\sum", "&#x229F;": "\\boxminus", "&#x229E;": "\\boxplus", "&#x2214;": "\\dot{+}", "&#x2213;": "+-", "&#x2212;": "-", "&#xB1;": "\\pm", "-": "-", "+": "+", "&#x2B46;": "\\Rrightarrow", "&#x2B45;": "\\Lleftarrow", "&#x29F4;": ":\\rightarrow", "&#x29EF;": "", "&#x29DF;": "\\bullet-\\bullet", "&#x299F;": "\\angle", "&#x299E;": "\\measuredangle", "&#x299D;": "\\measuredangle", "&#x299C;": "\\perp", "&#x299B;": "\\measuredangle", "&#x299A;": "", "&#x2999;": "\\vdots", "&#x297F;": "", "&#x297E;": "", "&#x297D;": "\\prec", "&#x297C;": "\\succ", "&#x297B;": "\\underset{\\rightarrow}{\\supset}", "&#x297A;": "", "&#x2979;": "\\underset{\\rightarrow}{\\subset}", "&#x2978;": "\\underset{\\rightarrow}{>}", "&#x2977;": "", "&#x2976;": "\\underset{\\leftarrow}{<}", "&#x2975;": "\\underset{\\approx}{\\rightarrow}", "&#x2974;": "\\underset{\\sim}{\\rightarrow}", "&#x2973;": "\\underset{\\sim}{\\leftarrow}", "&#x2972;": "\\overset{\\sim}{\\rightarrow}", "&#x2971;": "\\overset{=}{\\rightarrow}", "&#x2970;": "", "&#x296F;": "", "&#x296E;": "", "&#x296D;": "\\overline{\\rightharpoondown}", "&#x296C;": "\\underline{\\rightharpoonup}", "&#x296B;": "\\overline{\\leftharpoondown}", "&#x296A;": "\\underline{\\leftharpoonup}", "&#x2969;": "\\rightleftharpoons", "&#x2968;": "\\rightleftharpoons", "&#x2967;": "\\rightleftharpoons", "&#x2966;": "\\rightleftharpoons", "&#x2965;": "\\Downarrow", "&#x2964;": "\\Rightarrow", "&#x2963;": "\\Uparrow", "&#x2962;": "\\Leftarrow", "&#x2961;": "\\downarrow", "&#x2960;": "\\uparrow", "&#x295F;": "\\rightarrow", "&#x295E;": "\\leftarrow", "&#x295D;": "\\downarrow", "&#x295C;": "\\uparrow", "&#x295B;": "\\rightarrow", "&#x295A;": "\\leftarrow", "&#x2959;": "\\downarrow", "&#x2958;": "\\uparrow", "&#x2957;": "\\rightarrow", "&#x2956;": "\\leftarrow", "&#x2955;": "\\downarrow", "&#x2954;": "\\uparrow", "&#x2953;": "\\rightarrow", "&#x2952;": "\\leftarrow", "&#x2951;": "\\updownarrow", "&#x2950;": "\\leftrightarrow", "&#x294F;": "\\updownarrow", "&#x294E;": "\\leftrightarrow", "&#x294D;": "\\updownarrow", "&#x294C;": "\\updownarrow", "&#x294B;": "\\leftrightarrow", "&#x294A;": "\\leftrightarrow", "&#x2949;": "", "&#x2948;": "\\leftrightarrow", "&#x2947;": "\\nrightarrow", "&#x2946;": "", "&#x2945;": "", "&#x2944;": "\\rightleftarrows", "&#x2943;": "\\leftrightarrows", "&#x2942;": "\\rightleftarrows", "&#x2941;": "\\circlearrowright", "&#x2940;": "\\circlearrowleft", "&#x293F;": "\\rightarrow", "&#x293E;": "\\leftarrow", "&#x293D;": "", "&#x293C;": "", "&#x293B;": "", "&#x293A;": "", "&#x2939;": "", "&#x2938;": "", "&#x2937;": "\\Rsh", "&#x2936;": "\\Lsh", "&#x2935;": "\\downarrow", "&#x2934;": "\\uparrow", "&#x2933;": "\\leadsto", "&#x2932;": "", "&#x2931;": "", "&#x2930;": "", "&#x292F;": "", "&#x292E;": "", "&#x292D;": "", "&#x292C;": "\\times", "&#x292B;": "\\times", "&#x292A;": "", "&#x2929;": "", "&#x2928;": "", "&#x2927;": "", "&#x2926;": "", "&#x2925;": "", "&#x2924;": "", "&#x2923;": "", "&#x2922;": "", "&#x2921;": "", "&#x2920;": "\\mapsto\\cdot", "&#x291F;": "\\cdot\\leftarrow", "&#x291E;": "\\rightarrow\\cdot", "&#x291D;": "\\leftarrow", "&#x291C;": "\\rightarrow", "&#x291B;": "\\leftarrow", "&#x291A;": "\\rightarrow", "&#x2919;": "\\leftarrow", "&#x2918;": "\\rightarrow", "&#x2917;": "\\rightarrow", "&#x2916;": "\\rightarrow", "&#x2915;": "\\rightarrow", "&#x2914;": "\\rightarrow", "&#x2913;": "\\downarrow", "&#x2912;": "\\uparrow", "&#x2911;": "\\rightarrow", "&#x2910;": "\\rightarrow", "&#x290F;": "\\rightarrow", "&#x290E;": "\\leftarrow", "&#x290D;": "\\rightarrow", "&#x290C;": "\\leftarrow", "&#x290B;": "\\Downarrow", "&#x290A;": "\\Uparrow", "&#x2909;": "\\uparrow", "&#x2908;": "\\downarrow", "&#x2907;": "\\Rightarrow", "&#x2906;": "\\Leftarrow", "&#x2905;": "\\mapsto", "&#x2904;": "\\nLeftrightarrow", "&#x2903;": "\\nRightarrow", "&#x2902;": "\\nLeftarrow", "&#x2901;": "\\rightsquigarrow", "&#x2900;": "\\rightsquigarrow", "&#x27FF;": "\\rightsquigarrow", "&#x27FE;": "\\Rightarrow", "&#x27FD;": "\\Leftarrow", "&#x27FC;": "\\mapsto", "&#x27FB;": "\\leftarrow", "&#x27FA;": "\\Longleftrightarrow", "&#x27F9;": "\\Longrightarrow", "&#x27F8;": "\\Longleftarrow", "&#x27F7;": "\\leftrightarrow", "&#x27F6;": "\\rightarrow", "&#x27F5;": "\\leftarrow", "&#x27F1;": "\\Downarrow", "&#x27F0;": "\\Uparrow", "&#x22B8;": "\\rightarrow", "&#x21FF;": "\\leftrightarrow", "&#x21FE;": "\\rightarrow", "&#x21FD;": "\\leftarrow", "&#x21FC;": "\\nleftrightarrow", "&#x21FB;": "\\nrightarrow", "&#x21FA;": "\\nleftarrow", "&#x21F9;": "\\nleftrightarrow", "&#x21F8;": "\\nrightarrow", "&#x21F7;": "\\nleftarrow", "&#x21F6;": "\\Rrightarrow", "&#x21F5;": "", "&#x21F4;": "\\rightarrow", "&#x21F3;": "\\Updownarrow", "&#x21F2;": "\\searrow", "&#x21F1;": "\\nwarrow", "&#x21F0;": "\\Leftarrow", "&#x21EF;": "\\Uparrow", "&#x21EE;": "\\Uparrow", "&#x21ED;": "\\Uparrow", "&#x21EC;": "\\Uparrow", "&#x21EB;": "\\Uparrow", "&#x21EA;": "\\Uparrow", "&#x21E9;": "\\Downarrow", "&#x21E8;": "\\Rightarrow", "&#x21E7;": "\\Uparrow", "&#x21E6;": "\\Leftarrow", "&#x21E5;": "\\rightarrow", "&#x21E4;": "\\leftarrow", "&#x21E3;": "\\downarrow", "&#x21E2;": "\\rightarrow", "&#x21E1;": "\\uparrow", "&#x21E0;": "\\leftarrow", "&#x21DF;": "\\downarrow", "&#x21DE;": "\\uparrow", "&#x21DD;": "\\rightsquigarrow", "&#x21DC;": "\\leftarrow", "&#x21DB;": "\\Rrightarrow", "&#x21DA;": "\\Lleftarrow", "&#x21D9;": "\\swarrow", "&#x21D8;": "\\searrow", "&#x21D7;": "\\nearrow", "&#x21D6;": "\\nwarrow", "&#x21D5;": "\\Updownarrow", "&#x21D4;": "\\Leftrightarrow", "&#x21D3;": "\\Downarrow", "&#x21D2;": "\\Rightarrow", "&#x21D1;": "\\Uparrow", "&#x21D0;": "\\Leftarrow", "&#x21CF;": "\\nRightarrow", "&#x21CE;": "\\nLeftrightarrow", "&#x21CD;": "\\nLeftarrow", "&#x21CC;": "\\rightleftharpoons", "&#x21CB;": "\\leftrightharpoons", "&#x21CA;": "\\downdownarrows", "&#x21C9;": "\\rightrightarrows", "&#x21C8;": "\\upuparrows", "&#x21C7;": "\\leftleftarrows", "&#x21C6;": "\\leftrightarrows", "&#x21C5;": "", "&#x21C4;": "\\rightleftarrows", "&#x21C3;": "\\downharpoonleft", "&#x21C2;": "\\downharpoonright", "&#x21C1;": "\\rightharpoondown", "&#x21C0;": "\\rightharpoonup", "&#x21BF;": "\\upharpoonleft", "&#x21BE;": "\\upharpoonright", "&#x21BD;": "\\leftharpoondown", "&#x21BC;": "\\leftharpoonup", "&#x21BB;": "\\circlearrowright", "&#x21BA;": "\\circlearrowleft", "&#x21B9;": "\\leftrightarrows", "&#x21B8;": "\\overline{\\nwarrow}", "&#x21B7;": "\\curvearrowright", "&#x21B6;": "\\curvearrowleft", "&#x21B5;": "\\swarrow", "&#x21B4;": "\\searrow", "&#x21B3;": "\\Rsh", "&#x21B2;": "\\Lsh", "&#x21B1;": "\\Rsh", "&#x21B0;": "\\Lsh", "&#x21AF;": "\\swarrow", "&#x21AE;": "", "&#x21AD;": "\\leftrightsquigarrow", "&#x21AC;": "\\looparrowright", "&#x21AB;": "\\looparrowleft", "&#x21AA;": "\\hookrightarrow", "&#x21A9;": "\\hookleftarrow", "&#x21A8;": "\\underline{\\updownarrow}", "&#x21A7;": "\\downarrow", "&#x21A6;": "\\rightarrowtail", "&#x21A5;": "\\uparrow", "&#x21A4;": "\\leftarrowtail", "&#x21A3;": "\\rightarrowtail", "&#x21A2;": "\\leftarrowtail", "&#x21A1;": "\\downarrow", "&#x21A0;": "\\twoheadrightarrow", "&#x219F;": "\\uparrow", "&#x219E;": "\\twoheadleftarrow", "&#x219D;": "\\nearrow", "&#x219C;": "\\nwarrow", "&#x219B;": "", "&#x219A;": "", "&#x2199;": "\\swarrow", "&#x2198;": "\\searrow", "&#x2197;": "\\nearrow", "&#x2196;": "\\nwarrow", "&#x2195;": "\\updownarrow", "&#x2194;": "\\leftrightarrow", "&#x2193;": "\\downarrow", "&#x2192;": "\\rightarrow", "&#x2191;": "\\uparrow", "&#x2190;": "\\leftarrow", "|||": "\\left|||\\right.", "||": "\\left\\|\\right.", "|": "\\left|\\right.", "&#x2AFE;": "", "&#x2AFD;": "//", "&#x2AFB;": "///", "&#x2AFA;": "", "&#x2AF9;": "", "&#x2AF8;": "", "&#x2AF7;": "", "&#x2AF6;": "\\vdots", "&#x2AF5;": "", "&#x2AF4;": "", "&#x2AF3;": "", "&#x2AF2;": "\\nparallel", "&#x2AF1;": "", "&#x2AF0;": "", "&#x2AEF;": "", "&#x2AEE;": "\\bcancel{\\mid}", "&#x2AED;": "", "&#x2AEC;": "", "&#x2AEB;": "", "&#x2AEA;": "", "&#x2AE9;": "", "&#x2AE8;": "\\underline{\\perp}", "&#x2AE7;": "\\overline{\\top}", "&#x2AE6;": "", "&#x2AE5;": "", "&#x2AE4;": "", "&#x2AE3;": "", "&#x2AE2;": "", "&#x2AE1;": "", "&#x2AE0;": "\\perp", "&#x2ADF;": "\\top", "&#x2ADE;": "\\dashv", "&#x2ADD;&#x338;": "", "&#x2ADD;": "", "&#x2ADB;": "\\pitchfork", "&#x2ADA;": "", "&#x2AD9;": "", "&#x2AD8;": "", "&#x2AD7;": "", "&#x2AD6;": "", "&#x2AD5;": "", "&#x2AD4;": "", "&#x2AD3;": "", "&#x2AD2;": "", "&#x2AD1;": "", "&#x2AD0;": "", "&#x2ACF;": "", "&#x2ACE;": "", "&#x2ACD;": "", "&#x2ACC;": "\\underset{\\neq}{\\supset}", "&#x2ACB;": "\\underset{\\neq}{\\subset}", "&#x2ACA;": "\\underset{\\approx}{\\supset}", "&#x2AC9;": "\\underset{\\approx}{\\subset}", "&#x2AC8;": "\\underset{\\sim}{\\supset}", "&#x2AC7;": "\\underset{\\sim}{\\subset}", "&#x2AC6;": "\\supseteqq", "&#x2AC5;": "\\subseteqq", "&#x2AC4;": "\\dot{\\supseteq}", "&#x2AC3;": "\\dot{\\subseteq}", "&#x2AC2;": "\\underset{\\times}{\\supset}", "&#x2AC1;": "\\underset{\\times}{\\subset}", "&#x2AC0;": "\\underset{+}{\\supset}", "&#x2ABF;": "\\underset{+}{\\subset}", "&#x2ABE;": "", "&#x2ABD;": "", "&#x2ABC;": "\\gg ", "&#x2ABB;": "\\ll", "&#x2ABA;": "\\underset{\\cancel{\\approx}}{\\succ}", "&#x2AB9;": "\\underset{\\cancel{\\approx}}{\\prec}", "&#x2AB8;": "\\underset{\\approx}{\\succ}", "&#x2AB7;": "\\underset{\\approx}{\\prec}", "&#x2AB6;": "\\underset{\\cancel{=}}{\\succ}", "&#x2AB5;": "\\underset{\\cancel{=}}{\\prec}", "&#x2AB4;": "\\underset{=}{\\succ}", "&#x2AB3;": "\\underset{=}{\\prec}", "&#x2AB2;": "", "&#x2AB1;": "", "&#x2AAE;": "", "&#x2AAD;": "\\underline{\\hcancel{>}}", "&#x2AAC;": "\\underline{\\hcancel{>}}", "&#x2AAB;": "\\hcancel{>}", "&#x2AAA;": "\\hcancel{<}", "&#x2AA9;": "", "&#x2AA8;": "", "&#x2AA7;": "\\vartriangleright", "&#x2AA6;": "\\vartriangleleft", "&#x2AA5;": "><", "&#x2AA4;": "><", "&#x2AA3;": "\\underline{\\ll}", "&#x2AA2;&#x338;": "\\cancel{\\gg}", "&#x2AA2;": "\\gg", "&#x2AA1;&#x338;": "\\cancel{\\ll}", "&#x2AA1;": "\\ll", "&#x2AA0;": "\\overset{\\sim}{\\geqq}", "&#x2A9F;": "\\overset{\\sim}{\\leqq}", "&#x2A9E;": "\\overset{\\sim}{>}", "&#x2A9D;": "\\overset{\\sim}{<}", "&#x2A9C;": "", "&#x2A9B;": "", "&#x2A9A;": "\\overset{=}{>}", "&#x2A99;": "\\overset{=}{<}", "&#x2A98;": "", "&#x2A97;": "", "&#x2A96;": "", "&#x2A95;": "", "&#x2A94;": "", "&#x2A93;": "", "&#x2A92;": "\\underset{=}{\\gtrless}", "&#x2A91;": "\\underset{=}{\\lessgtr}", "&#x2A90;": "\\underset{<}{\\gtrsim}", "&#x2A8F;": "\\underset{>}{\\lesssim}", "&#x2A8E;": "\\underset{\\simeq}{>}", "&#x2A8D;": "\\underset{\\simeq}{<}", "&#x2A8C;": "\\gtreqqless", "&#x2A8B;": "\\lesseqqgtr", "&#x2A8A;": "\\underset{\\cancel{\\approx}}{>}", "&#x2A89;": "\\underset{\\approx}{<}", "&#x2A86;": "\\underset{\\approx}{>}", "&#x2A85;": "\\underset{\\approx}{<}", "&#x2A84;": "", "&#x2A83;": "", "&#x2A82;": "", "&#x2A81;": "", "&#x2A80;": "", "&#x2A7F;": "", "&#x2A7E;&#x338;": "\\bcancel{\\geq}", "&#x2A7E;": "\\geq", "&#x2A7D;&#x338;": "\\bcancel{\\leq}", "&#x2A7D;": "\\leq", "&#x2A7C;": "", "&#x2A7B;": "", "&#x2A7A;": "", "&#x2A79;": "", "&#x2A78;": "\\overset{\\dots}{\\equiv}", "&#x2A77;": "", "&#x2A76;": "===", "&#x2A75;": "==", "&#x2A74;": "::=", "&#x2A73;": "", "&#x2A72;": "\\underset{=}{+}", "&#x2A71;": "\\overset{=}{+}", "&#x2A70;": "\\overset{\\approx}{=}", "&#x2A6F;": "\\overset{\\wedge}{=}", "&#x2A6E;": "\\overset{*}{=}", "&#x2A6D;": "\\dot{\\approx}", "&#x2A6C;": "", "&#x2A6B;": "", "&#x2A6A;": "\\dot{\\sim}", "&#x2A69;": "", "&#x2A68;": "", "&#x2A67;": "\\dot{\\equiv}", "&#x2A66;": "\\underset{\\cdot}{=}", "&#x2A65;": "", "&#x2A64;": "", "&#x2A63;": "\\underset{=}{\\vee}", "&#x2A62;": "\\overset{=}{\\vee}", "&#x2A61;": "ul(vv)", "&#x2A60;": "\\underset{=}{\\wedge}", "&#x2A5F;": "\\underline{\\wedge}", "&#x2A5E;": "\\overset{=}{\\wedge}", "&#x2A5D;": "\\hcancel{\\vee}", "&#x2A5C;": "\\hcancel{\\wedge}", "&#x2A5B;": "", "&#x2A5A;": "", "&#x2A59;": "", "&#x2A58;": "\\vee", "&#x2A57;": "\\wedge", "&#x2A56;": "", "&#x2A55;": "", "&#x2A54;": "", "&#x2A53;": "", "&#x2A52;": "\\dot{\\vee}", "&#x2A51;": "\\dot{\\wedge}", "&#x2A50;": "", "&#x2A4F;": "", "&#x2A4E;": "", "&#x2A4D;": "\\overline{\\cap}", "&#x2A4C;": "\\overline{\\cup}", "&#x2A4B;": "", "&#x2A4A;": "", "&#x2A49;": "", "&#x2A48;": "", "&#x2A47;": "", "&#x2A46;": "", "&#x2A45;": "", "&#x2A44;": "", "&#x2A43;": "\\overline{\\cap}", "&#x2A42;": "\\overline{\\cup}", "&#x2A41;": "", "&#x2A40;": "", "&#x2A3E;": "", "&#x2A3D;": "\\llcorner", "&#x2A3C;": "\\lrcorner", "&#x2A3B;": "", "&#x2A3A;": "", "&#x2A39;": "", "&#x2A38;": "", "&#x2A37;": "", "&#x2A36;": "\\hat{\\otimes}", "&#x2A35;": "", "&#x2A34;": "", "&#x2A33;": "", "&#x2A32;": "\\underline{\\times}", "&#x2A31;": "\\underline{\\times}", "&#x2A30;": "\\dot{\\times}", "&#x2A2E;": "", "&#x2A2D;": "", "&#x2A2C;": "", "&#x2A2B;": "", "&#x2A2A;": "", "&#x2A29;": "", "&#x2A28;": "", "&#x2A27;": "", "&#x2A26;": "\\underset{\\sim}{+}", "&#x2A25;": "\\underset{\\circ}{+}", "&#x2A24;": "\\overset{\\sim}{+}", "&#x2A23;": "\\hat{+}", "&#x2A22;": "\\dot{+}", "&#x2A21;": "\\upharpoonright", "&#x2A20;": ">>", "&#x2A1F;": "", "&#x2A1E;": "\\triangleleft", "&#x2A1D;": "\\bowtie", "&#x29FF;": "", "&#x29FE;": "+", "&#x29FB;": "\\hcancel{|||}", "&#x29FA;": "\\hcancel{||}", "&#x29F9;": "\\backslash", "&#x29F8;": "/", "&#x29F7;": "hcancel{\backslash}", "&#x29F6;": "", "&#x29F5;": "\\backslash", "&#x29F2;": "\\Phi", "&#x29F1;": "", "&#x29F0;": "", "&#x29EE;": "", "&#x29ED;": "", "&#x29EC;": "", "&#x29EB;": "\\lozenge", "&#x29EA;": "", "&#x29E9;": "", "&#x29E8;": "", "&#x29E7;": "\\ddagger", "&#x29E2;": "\\sqcup\\sqcup", "&#x29E1;": "", "&#x29E0;": "\\square", "&#x29DE;": "", "&#x29DD;": "", "&#x29DC;": "", "&#x29DB;": "\\{\\{", "&#x29D9;": "\\{", "&#x29D8;": "\\}", "&#x29D7;": "", "&#x29D6;": "", "&#x29D5;": "\\bowtie", "&#x29D4;": "\\bowtie", "&#x29D3;": "\\bowtie", "&#x29D2;": "\\bowtie", "&#x29D1;": "\\bowtie", "&#x29D0;&#x338;": "| \\not\\triangleright", "&#x29D0;": "| \\triangleright", "&#x29CF;&#x338;": "\\not\\triangleleft |", "&#x29CF;": "\\triangleleft |", "&#x29CE;": "", "&#x29CD;": "\\triangle", "&#x29CC;": "", "&#x29CB;": "\\underline{\\triangle}", "&#x29CA;": "\\dot{\\triangle}", "&#x29C9;": "", "&#x29C8;": "\\boxed{\\circ}", "&#x29C7;": "\\boxed{\\circ}", "&#x29C6;": "\\boxed{\\rightarrow}", "&#x29C5;": "\\bcancel{\\square}", "&#x29C4;": "\\cancel{\\square}", "&#x29C3;": "\\odot", "&#x29C2;": "\\odot", "&#x29BF;": "\\odot", "&#x29BE;": "\\odot", "&#x29BD;": "\\varnothing", "&#x29BC;": "\\oplus", "&#x29BB;": "\\otimes", "&#x29BA;": "", "&#x29B9;": "\\varnothing", "&#x29B8;": "\\varnothing", "&#x29B7;": "\\ominus", "&#x29B6;": "\\ominus", "&#x29B5;": "\\ominus", "&#x29B4;": "\\vec{\\varnothing}", "&#x29B3;": "\\vec{\\varnothing}", "&#x29B2;": "\\dot{\\varnothing}", "&#x29B1;": "\\overline{\\varnothing}", "&#x29B0;": "\\varnothing", "&#x29AF;": "", "&#x29AE;": "", "&#x29AD;": "", "&#x29AC;": "", "&#x29AB;": "", "&#x29AA;": "", "&#x29A9;": "", "&#x29A8;": "", "&#x29A7;": "", "&#x29A6;": "", "&#x29A5;": "", "&#x29A4;": "", "&#x29A3;": "", "&#x29A2;": "", "&#x29A1;": "\\not\\lor", "&#x29A0;": "\\bcancel{>}", "&#x2982;": ":", "&#x2981;": "\\circ", "&#x2758;": "|", "&#x25B2;": "\\bigtriangleup", "&#x22FF;": "\\Epsilon", "&#x22FE;": "\\overline{\\ni}", "&#x22FD;": "\\overline{\\ni}", "&#x22FC;": "\\in", "&#x22FB;": "\\in", "&#x22FA;": "\\in", "&#x22F9;": "\\underline{\\in}", "&#x22F8;": "\\underline{\\in}", "&#x22F7;": "\\overline{\\in}", "&#x22F6;": "\\overline{\\in}", "&#x22F5;": "\\dot{\\in}", "&#x22F4;": "\\in", "&#x22F3;": "\\in", "&#x22F2;": "\\in", "&#x22F0;": "\\ddots", "&#x22E9;": "\\underset{\\sim}{\\succ}", "&#x22E8;": "\\underset{\\sim}{\\prec}", "&#x22E7;": "\\underset{\\not\\sim}{>}", "&#x22E6;": "\\underset{\\not\\sim}{<}", "&#x22E5;": "\\not\\sqsupseteq", "&#x22E4;": "\\not\\sqsubseteq", "&#x22E3;": "\\not\\sqsupseteq", "&#x22E2;": "\\not\\sqsubseteq", "&#x22E1;": "\\nsucc", "&#x22E0;": "\\nprec", "&#x22DF;": "\\succ", "&#x22DE;": "\\prec", "&#x22DD;": "\\overline{>}", "&#x22DC;": "\\overline{<}", "&#x22DB;": "\\underset{>}{\\leq}", "&#x22DA;": "\\underset{<}{\\geq}", "&#x22D5;": "\\#", "&#x22D3;": "\\cup", "&#x22D2;": "\\cap", "&#x22D1;": "\\supset", "&#x22D0;": "\\subset", "&#x22CF;": "\\wedge", "&#x22CE;": "\\vee", "&#x22CD;": "\\simeq", "&#x22C8;": "\\bowtie", "&#x22C7;": "\\ast", "&#x22C6;": "\\star", "&#x22C4;": "\\diamond", "&#x22BF;": "\\triangle", "&#x22BE;": "\\measuredangle", "&#x22BD;": "\\overline{\\lor}", "&#x22BC;": "\\overline{\\land}", "&#x22BB;": "\\underline{\\lor}", "&#x22BA;": "\\top", "&#x22B9;": "", "&#x22B7;": "\\circ\\multimap", "&#x22B6;": "\\circ\\multimap", "&#x22B3;": "\\triangleright", "&#x22B2;": "\\triangleleft", "&#x22B1;": "\\succ", "&#x22B0;": "\\prec", "&#x22AB;": "|\\models", "&#x22AA;": "|\\models", "&#x22A7;": "\\models", "&#x22A6;": "\\vdash", "&#x229D;": "\\ominus", "&#x229C;": "\\ominus", "&#x229B;": "\\odot", "&#x229A;": "\\odot", "&#x2294;": "\\sqcup", "&#x2293;": "\\sqcap", "&#x2292;": "\\sqsupseteq", "&#x2291;": "\\sqsubseteq", "&#x2290;&#x338;": "\\not\\sqsupset", "&#x2290;": "\\sqsupset", "&#x228F;&#x338;": "\\not\\sqsubset", "&#x228F;": "\\sqsubset", "&#x228E;": "\\cup", "&#x228D;": "\\cup", "&#x228C;": "\\cup", "&#x227F;&#x338;": "\\not\\succsim", "&#x227F;": "\\succsim", "&#x227E;": "\\precsim", "&#x2279;": "\\not\\overset{>}{<}", "&#x2278;": "\\not\\overset{>}{<}", "&#x2277;": "\\overset{>}{<}", "&#x2276;": "\\overset{<}{>}", "&#x2275;": "\\not\\geg", "&#x2274;": "\\not\\leq", "&#x2273;": "\\geg", "&#x2272;": "\\leq", "&#x226C;": "", "&#x2267;": "\\geg", "&#x2266;&#x338;": "\\not\\leq", "&#x2266;": "\\leq", "&#x2263;": "\\overset{=}{=} ", "&#x225E;": "\\overset{m}{=} ", "&#x225D;": "\\overset{def}{=}", "&#x2258;": "=", "&#x2256;": "=", "&#x2255;": "=:", "&#x2253;": "\\doteq", "&#x2252;": "\\doteq", "&#x2251;": "\\doteq", "&#x2250;": "\\doteq", "&#x224F;&#x338;": "", "&#x224F;": "", "&#x224E;&#x338;": "", "&#x224E;": "", "&#x224C;": "\\approx", "&#x224B;": "\\approx", "&#x224A;": "\\approx", "&#x2242;&#x338;": "\\neq", "&#x2242;": "=", "&#x223F;": "\\sim", "&#x223E;": "\\infty", "&#x223D;&#x331;": "\\sim", "&#x223D;": "\\sim", "&#x223B;": "\\sim", "&#x223A;": ":-:", "&#x2239;": "-:", "&#x2238;": "\\bot", "&#x2237;": "::", "&#x2236;": ":", "&#x2223;": "|", "&#x221F;": "\\llcorner", "&#x2219;": "\\cdot", "&#x2218;": "\\circ", "&#x2217;": "*", "&#x2215;": "/", "&#x220E;": "\\square", "&#x220D;": "\\ni", "&#x220A;": "\\in", "&#x2206;": "\\Delta", "&#x2044;": "/", "&#x2AB0;&#x338;": "\\nsucceq", "&#x2AB0;": "\\succeq", "&#x2AAF;&#x338;": "\\npreceq", "&#x2AAF;": "\\preceq", "&#x2A88;": "\\ngeqslant", "&#x2A87;": "\\nleqslant", "&#x29F3;": "\\Phi", "&#x29E6;": "\\models", "&#x29E5;": "\\not\\equiv", "&#x29E4;": "\\approx\\neq", "&#x29E3;": "\\neq", "&#x29C1;": "\\circle", "&#x29C0;": "\\circle", "&#x25E6;": "\\circle", "&#x25D7;": "\\circle", "&#x25D6;": "\\circle", "&#x25CF;": "\\circle", "&#x25CE;": "\\circledcirc", "&#x25CD;": "\\circledcirc", "&#x25CC;": "\\circledcirc", "&#x25C9;": "\\circledcirc", "&#x25C8;": "\\diamond", "&#x25C7;": "\\diamond", "&#x25C6;": "\\diamond", "&#x25C5;": "\\triangleleft", "&#x25C4;": "\\triangleleft", "&#x25C3;": "\\triangleleft", "&#x25C2;": "\\triangleleft", "&#x25C1;": "\\triangleleft", "&#x25C0;": "\\triangleleft", "&#x25BF;": "\\triangledown", "&#x25BE;": "\\triangledown", "&#x25BD;": "\\triangledown", "&#x25BC;": "\\triangledown", "&#x25B9;": "\\triangleright", "&#x25B8;": "\\triangleright", "&#x25B7;": "\\triangleright", "&#x25B6;": "\\triangleright", "&#x25B5;": "\\triangle", "&#x25B4;": "\\triangle", "&#x25B3;": "\\triangle", "&#x25B1;": "\\square", "&#x25B0;": "\\square", "&#x25AF;": "\\square", "&#x25AE;": "\\square", "&#x25AD;": "\\square", "&#x25AB;": "\\square", "&#x25AA;": "\\square", "&#x25A1;": "\\square", "&#x25A0;": "\\square", "&#x22ED;": "\\not\\triangleright", "&#x22EC;": "\\not\\triangleleft", "&#x22EB;": "\\not\\triangleright", "&#x22EA;": "\\not\\triangleleft", "&#x22D9;": "\\ggg", "&#x22D8;": "\\lll", "&#x22D7;": "*>", "&#x22D6;": "<*", "&#x22D4;": "\\pitchfork", "&#x22CC;": "", "&#x22CB;": "", "&#x22CA;": "\\rtimes", "&#x22C9;": "\\ltimes", "&#x22B5;": "\\triangleright", "&#x22B4;": "", "&#x22A5;": "\\bot", "&#x2281;": "\\nsucc", "&#x2280;": "\\preceq", "&#x227D;": "\\succeq", "&#x227C;": "\\preceq", "&#x227B;": "\\succ", "&#x227A;": "\\prec", "&#x2271;": "\\geq/", "&#x2270;": "\\leq/", "&#x226D;": "\\neq", "&#x226B;&#x338;": "\\not\\gg", "&#x226B;": "\\gg", "&#x226A;&#x338;": "\\not\\ll", "&#x226A;": "\\ll", "&#x2269;": "\\ngeqslant", "&#x2268;": "\\nleqslant", "&#x2261;": "\\equiv", "&#x225F;": "\\doteq", "&#x225C;": "\\triangleq", "&#x225B;": "\\doteq", "&#x225A;": "\\triangleq", "&#x2259;": "\\triangleq", "&#x2257;": "\\doteq", "&#x2254;": ":=", "&#x224D;": "\\asymp", "&#x2247;": "\\ncong", "&#x2246;": "\\ncong", "&#x2245;": "\\cong", "&#x2244;": "\\not\\simeq", "&#x2243;": "\\simeq", "&#x2241;": "\\not\\sim", "&#x2226;": "\\not\\parallel", "&#x2225;": "\\parallel", "&#x2224;": "\\not|", "&#x221D;": "\\propto", "==": "==", "=": "=", ":=": ":=", "/=": "=", "-=": "-=", "+=": "+=", "*=": "*=", "!=": "!=", "&#x2260;": "\\neq", "&#x2262;": "\\equiv /", "&#x2249;": "\\approx /", "&#x223C;": "sim", "&#x2248;": "\\approx", "&#x226E;": "</", "&lt;": "<", "&#x226F;": ">/", ">=": ">=", ">": ">", "&#x2265;": "\\geq", "&#x2264;": "\\leq", "&lt;=": "<=", "&#x228B;": "\\supsetneq", "&#x228A;": "\\subsetneq", "&#x2289;": "\\nsupseteq", "&#x2288;": "\\nsubseteq", "&#x2287;": "\\supseteq", "&#x2286;": "\\subseteq", "&#x2285;": "\\not\\supset", "&#x2284;": "\\not\\subset", "&#x2283;&#x20D2;": "\\supset |", "&#x2283;": "\\supset", "&#x2282;&#x20D2;": "\\subset |", "&#x2282;": "\\subset", "&#x220C;": "\\not\\in", "&#x2209;": "\\notin", "&#x2208;": "\\in", "&#x2201;": "C", "&#x2204;": "\\nexists", "&#x2203;": "\\exists", "&#x2200;": "\\forall", "&#x2227;": "\\land", "&amp;&amp;": "\\&\\&", "&#x2228;": "\\lor", "&#x22AF;": "\\cancel{\\vDash}", "&#x22AE;": "\\cancel{\\Vdash}", "&#x22AD;": "\\nvDash", "&#x22AC;": "\\nvDash", "&#x22A9;": "\\Vdash", "&#x22A8;": "\\vDash", "&#x22A4;": "\\top", "&#x22A3;": "\\dashv", "&#x22A2;": "\\vdash", "&#x220B;": "\\ni", "&#x22F1;": "\\ddots", "&#x22EF;": "\\hdots", "&#x22EE;": "\\vdots", "&#x2026;": "\\hdots", "&#x3F6;": "\\ni", ":": ":", "...": "\\cdots", "..": "..", "->": "->", "&#x2235;": "\\because", "&#x2234;": "\\therefore ", "&#x2063;": "", ",": ",", ";": ";", "&#x29FD;": "\\}", "&#x29FC;": "\\{", "&#x2998;": "\\]", "&#x2997;": "\\[", "&#x2996;": "\\ll", "&#x2995;": "\\gg", "&#x2994;": "\\gg", "&#x2993;": "\\ll", "&#x2992;": "\\gg", "&#x2991;": "\\ll", "&#x2990;": "\\]", "&#x298F;": "\\]", "&#x298E;": "\\]", "&#x298D;": "\\[", "&#x298C;": "\\[", "&#x298B;": "\\]", "&#x298A;": "\\triangleright", "&#x2989;": "\\triangleleft", "&#x2988;": "|\\)", "&#x2987;": "\\(|", "&#x2986;": "|\\)", "&#x2985;": "\\(\\(", "&#x2984;": "|\\}", "&#x2983;": "\\{|", "&#x2980;": "\\||", "&#x27EF;": "\\left. \\right]", "&#x27EE;": "\\left[ \\right.", "&#x27ED;": "\\left. \\right]]", "&#x27EC;": "\\left[[ \\right.", "&#x27EB;": "\\gg", "&#x27EA;": "\\ll", "&#x27E9;": "\\rangle", "&#x27E8;": "\\langle", "&#x27E7;": "\\left. \\right]]", "&#x27E6;": "\\left[[ \\right.", "&#x2773;": "\\left.\\right)", "&#x2772;": "\\left(\\right.", "&#x232A;": "\\rangle", "&#x2329;": "\\langle", "&#x230B;": "\\rfloor", "&#x230A;": "\\lfloor", "&#x2309;": "\\rceil", "&#x2308;": "\\lceil", "&#x2016;": "\\parallel", "}": "\\left.\\right\\}", "{": "\\left\\{\\right.", "]": "\\left]\\right.", "[": "\\left[\\right.", ")": "\\left.\\right)", "(": "\\left(\\right.", "&#x201D;": '"', "&#x201C;": "``", "&#x2019;": "'", "&#x2018;": "`", "%CE%B1": "\\alpha", "%CE%B2": "\\beta", "%CE%B3": "\\gamma", "%CE%93": "\\Gamma", "%CE%B4": "\\delta", "%CE%94": "\\Delta", "%CF%B5": "\\epsilon", "%CE%B6": "\\zeta", "%CE%B7": "\\eta", "%CE%B8": "\\theta", "%CE%98": "\\Theta", "%CE%B9": "\\iota", "%CE%BA": "\\kappa", "%CE%BB": "\\lambda", "%CE%BC": "\\mu", "%CE%BD": "\\nu", "%CE%BF": "\\omicron", "%CF%80": "\\pi", "%CE%A0": "\\Pi", "%CF%81": "\\pho", "%CF%83": "\\sigma", "%CE%A3": "\\Sigma", "%CF%84": "\\tau", "%CF%85": "\\upsilon", "%CE%A5": "\\Upsilon", "%CF%95": "\\phi", "%CE%A6": "\\Phi", "%CF%87": "\\chi", "%CF%88": "\\psi", "%CE%A8": "\\Psi", "%CF%89": "\\omega", "%CE%A9": "\\Omega" }, u = { _: "\\underline", "\u23E1": "\\underbrace", "\u23E0": "\\overbrace", "\u23DF": "\\underbrace", "\u23DE": "\\overbrace", "\u23DD": "\\underbrace", "\u23DC": "\\overbrace", "\u23B5": "\\underbrace", "\u23B4": "\\overbrace", "\u20DC": "\\square", "\u20DB": "\\square", "\u2064": "", "\u2057": "''''", "\u203E": "\\overline", "\u2037": "```", "\u2036": "``", "\u2035": "`", "\u2034": "'''", "\u2033": "''", "\u201F": "``", "\u201E": ",,", "\u201B": "`", "\u201A": ",", "^": "\\hat", "\u02F7": "\\sim", "\u02DD": "\\sim", "\u02DC": "\\sim", "\u02DA": "\\circ", "\u02D9": "\\cdot", "\u02D8": " ", "\u02CD": "\\_", "\u02CB": "\u02CB", "\u02CA": "\u02CA", "\u02C9": "\u02C9", "\u02C7": "", "\u02C6": "\\hat", "\xBA": "o", "\xB9": "1", "\xB8": ",", "\xB4": "\xB4", "\xB3": "3", "\xB2": "2", "\xB0": "\\circ", "\xAF": "\\bar", "\xAA": "a", "\u219B": "\\nrightarrow", "\xA8": "\\cdot\\cdot", "~": "\\sim", "`": "`", "--": "--", "++": "++", "&": "\\&", "\u221C": "\\sqrt[4]{}", "\u221B": "\\sqrt[3]{}", "\u221A": "\\sqrt{}", "\u2146": "d", "\u2145": "\\mathbb{D}", "?": "?", "@": "@", "//": "//", "!!": "!!", "!": "!", "\u266F": "\\#", "\u266E": "", "\u266D": "", "\u2032": "'", "<>": "<>", "**": "\\star\\star", "\u2207": "\\nabla", "\u2202": "\\partial", "\u2299": "\\bigodot", "\xAC": "\\neg", "\u2222": "\\measuredangle", "\u2221": "\\measuredangle", "\u2220": "\\angle", "\xF7": "\\div", "/": "/", "\u2216": "\\backslash", "\\": "\\backslash", "%": "\\%", "\u2297": "\\bigotimes", "\xB7": "\\cdot", "\u2A3F": "\\coprod", "\u2A2F": "\\times", "\u22C5": "\\cdot", "\u22A1": "\\boxdot", "\u22A0": "\\boxtimes", "\u2062": "", "\u2061": "", "\u2043": "-", "\u2022": "\\cdot", ".": ".", "*": "\\star", "\u222A": "\\cup", "\u2229": "\\cap", "\u2210": "\\coprod", "\u220F": "\\prod", "\u2240": "", "\u2AFF": "", "\u2AFC": "\\mid\\mid\\mid", "\u2A09": "\\times", "\u2A08": "", "\u2A07": "", "\u2A06": "\\sqcup", "\u2A05": "\\sqcap", "\u2A02": "\\otimes", "\u2A00": "\\odot", "\u22C2": "\\cap", "\u22C1": "\\vee", "\u22C0": "\\wedge", "\u2A04": "\\uplus", "\u2A03": "\\cup", "\u22C3": "\\cup", "\u2A1C": "\\underline{\\int}", "\u2A1B": "\\overline{\\int}", "\u2A1A": "\\int", "\u2A19": "\\int", "\u2A18": "\\int", "\u2A17": "\\int", "\u2A16": "\\oint", "\u2A15": "\\oint", "\u2A14": "\\int", "\u2A13": "\\int", "\u2A12": "\\int", "\u2A11": "\\int", "\u2A10": "\\int", "\u2A0F": "\\bcancel{\\int}", "\u2A0E": "", "\u2A0D": "\\hcancel{\\int}", "\u2A0C": "\\iiiint", "\u2233": "\\oint", "\u2232": "\\oint", "\u2231": "\\int", "\u2230": "\\oiint", "\u222F": "\\oiint", "\u222E": "\\oint", "\u222B": "\\int", "\u2A01": "\\oplus", "\u2298": "\\oslash", "\u2296": "\\ominus", "\u2295": "\\oplus", "\u222D": "\\iiint", "\u222C": "\\iint", "\u2A0B": "", "\u2A0A": "", "\u2211": "\\sum", "\u229F": "\\boxminus", "\u229E": "\\boxplus", "\u2214": "\\dot{+}", "\u2213": "+-", "\u2212": "-", "\xB1": "\\pm", "-": "-", "+": "+", "\u2B46": "\\Rrightarrow", "\u2B45": "\\Lleftarrow", "\u29F4": ":\\rightarrow", "\u29EF": "", "\u29DF": "\\bullet-\\bullet", "\u299F": "\\angle", "\u299E": "\\measuredangle", "\u299D": "\\measuredangle", "\u299C": "\\perp", "\u299B": "\\measuredangle", "\u299A": "", "\u2999": "\\vdots", "\u297F": "", "\u297E": "", "\u297D": "\\prec", "\u297C": "\\succ", "\u297B": "\\underset{\\rightarrow}{\\supset}", "\u297A": "", "\u2979": "\\underset{\\rightarrow}{\\subset}", "\u2978": "\\underset{\\rightarrow}{>}", "\u2977": "", "\u2976": "\\underset{\\leftarrow}{<}", "\u2975": "\\underset{\\approx}{\\rightarrow}", "\u2974": "\\underset{\\sim}{\\rightarrow}", "\u2973": "\\underset{\\sim}{\\leftarrow}", "\u2972": "\\overset{\\sim}{\\rightarrow}", "\u2971": "\\overset{=}{\\rightarrow}", "\u2970": "", "\u296F": "", "\u296E": "", "\u296D": "\\overline{\\rightharpoondown}", "\u296C": "\\underline{\\rightharpoonup}", "\u296B": "\\overline{\\leftharpoondown}", "\u296A": "\\underline{\\leftharpoonup}", "\u2969": "\\rightleftharpoons", "\u2968": "\\rightleftharpoons", "\u2967": "\\rightleftharpoons", "\u2966": "\\rightleftharpoons", "\u2965": "\\Downarrow", "\u2964": "\\Rightarrow", "\u2963": "\\Uparrow", "\u2962": "\\Leftarrow", "\u2961": "\\downarrow", "\u2960": "\\uparrow", "\u295F": "\\rightarrow", "\u295E": "\\leftarrow", "\u295D": "\\downarrow", "\u295C": "\\uparrow", "\u295B": "\\rightarrow", "\u295A": "\\leftarrow", "\u2959": "\\downarrow", "\u2958": "\\uparrow", "\u2957": "\\rightarrow", "\u2956": "\\leftarrow", "\u2955": "\\downarrow", "\u2954": "\\uparrow", "\u2953": "\\rightarrow", "\u2952": "\\leftarrow", "\u2951": "\\updownarrow", "\u2950": "\\leftrightarrow", "\u294F": "\\updownarrow", "\u294E": "\\leftrightarrow", "\u294D": "\\updownarrow", "\u294C": "\\updownarrow", "\u294B": "\\leftrightarrow", "\u294A": "\\leftrightarrow", "\u2949": "", "\u2948": "\\leftrightarrow", "\u2947": "\\nrightarrow", "\u2946": "", "\u2945": "", "\u2944": "\\rightleftarrows", "\u2943": "\\leftrightarrows", "\u2942": "\\rightleftarrows", "\u2941": "\\circlearrowright", "\u2940": "\\circlearrowleft", "\u293F": "\\rightarrow", "\u293E": "\\leftarrow", "\u293D": "\\leftarrow", "\u293C": "\\rightarrow", "\u293B": "\\rightarrow", "\u293A": "\\leftarrow", "\u2939": "\\downarrow", "\u2938": "\\downarrow", "\u2937": "\\Rsh", "\u2936": "\\Lsh", "\u2935": "\\downarrow", "\u2934": "\\uparrow", "\u2933": "\\rightarrow", "\u2932": "\\leftarrow", "\u2931": " ", "\u2930": " ", "\u292F": " ", "\u292E": " ", "\u292D": " ", "\u292C": "\\times", "\u292B": "\\times", "\u292A": " ", "\u2929": " ", "\u2928": " ", "\u2927": " ", "\u2926": " ", "\u2925": " ", "\u2924": " ", "\u2923": " ", "\u2922": " ", "\u2921": " ", "\u2920": "\\mapsto\\cdot", "\u291F": "\\cdot\\leftarrow", "\u291E": "\\rightarrow\\cdot", "\u291D": "\\leftarrow", "\u291C": "\\rightarrow", "\u291B": "\\leftarrow", "\u291A": "\\rightarrow", "\u2919": "\\leftarrow", "\u2918": "\\rightarrow", "\u2917": "\\rightarrow", "\u2916": "\\rightarrow", "\u2915": "\\rightarrow", "\u2914": "\\rightarrow", "\u2913": "\\downarrow", "\u2912": "\\uparrow", "\u2911": "\\rightarrow", "\u2910": "\\rightarrow", "\u290F": "\\rightarrow", "\u290E": "\\leftarrow", "\u290D": "\\rightarrow", "\u290C": "\\leftarrow", "\u290B": "\\Downarrow", "\u290A": "\\Uparrow", "\u2909": "\\uparrow", "\u2908": "\\downarrow", "\u2907": "\\Rightarrow", "\u2906": "\\Leftarrow", "\u2905": "\\mapsto", "\u2904": "\\nLeftrightarrow", "\u2903": "\\nRightarrow", "\u2902": "\\nLeftarrow", "\u2901": "\\rightsquigarrow", "\u2900": "\\rightsquigarrow", "\u27FF": "\\rightsquigarrow", "\u27FE": "\\Rightarrow", "\u27FD": "\\Leftarrow", "\u27FC": "\\mapsto", "\u27FB": "\\leftarrow", "\u27FA": "\\Longleftrightarrow", "\u27F9": "\\Longrightarrow", "\u27F8": "\\Longleftarrow", "\u27F7": "\\leftrightarrow", "\u27F6": "\\rightarrow", "\u27F5": "\\leftarrow", "\u27F1": "\\Downarrow", "\u27F0": "\\Uparrow", "\u22B8": "\\rightarrow", "\u21FF": "\\leftrightarrow", "\u21FE": "\\rightarrow", "\u21FD": "\\leftarrow", "\u21FC": "\\nleftrightarrow", "\u21FB": "\\nrightarrow", "\u21FA": "\\nleftarrow", "\u21F9": "\\nleftrightarrow", "\u21F8": "\\nrightarrow", "\u21F7": "\\nleftarrow", "\u21F6": "\\Rrightarrow", "\u21F5": "", "\u21F4": "\\rightarrow", "\u21F3": "\\Updownarrow", "\u21F2": "\\searrow", "\u21F1": "\\nwarrow", "\u21F0": "\\Leftarrow", "\u21EF": "\\Uparrow", "\u21EE": "\\Uparrow", "\u21ED": "\\Uparrow", "\u21EC": "\\Uparrow", "\u21EB": "\\Uparrow", "\u21EA": "\\Uparrow", "\u21E9": "\\Downarrow", "\u21E8": "\\Rightarrow", "\u21E7": "\\Uparrow", "\u21E6": "\\Leftarrow", "\u21E5": "\\rightarrow", "\u21E4": "\\leftarrow", "\u21E3": "\\downarrow", "\u21E2": "\\rightarrow", "\u21E1": "\\uparrow", "\u21E0": "\\leftarrow", "\u21DF": "\\downarrow", "\u21DE": "\\uparrow", "\u21DD": "\\rightsquigarrow", "\u21DC": "\\leftarrow", "\u21DB": "\\Rrightarrow", "\u21DA": "\\Lleftarrow", "\u21D9": "\\swarrow", "\u21D8": "\\searrow", "\u21D7": "\\nearrow", "\u21D6": "\\nwarrow", "\u21D5": "\\Updownarrow", "\u21D4": "\\Leftrightarrow", "\u21D3": "\\Downarrow", "\u21D2": "\\Rightarrow", "\u21D1": "\\Uparrow", "\u21D0": "\\Leftarrow", "\u21CF": "\\nRightarrow", "\u21CE": "\\nLeftrightarrow", "\u21CD": "\\nLeftarrow", "\u21CC": "\\rightleftharpoons", "\u21CB": "\\leftrightharpoons", "\u21CA": "\\downdownarrows", "\u21C9": "\\rightrightarrows", "\u21C8": "\\upuparrows", "\u21C7": "\\leftleftarrows", "\u21C6": "\\leftrightarrows", "\u21C5": "", "\u21C4": "\\rightleftarrows", "\u21C3": "\\downharpoonleft", "\u21C2": "\\downharpoonright", "\u21C1": "\\rightharpoondown", "\u21C0": "\\rightharpoonup", "\u21BF": "\\upharpoonleft", "\u21BE": "\\upharpoonright", "\u21BD": "\\leftharpoondown", "\u21BC": "\\leftharpoonup", "\u21BB": "\\circlearrowright", "\u21BA": "\\circlearrowleft", "\u21B9": "\\leftrightarrows", "\u21B8": "\\overline{\\nwarrow}", "\u21B7": "\\curvearrowright", "\u21B6": "\\curvearrowleft", "\u21B5": "\\swarrow", "\u21B4": "\\searrow", "\u21B3": "\\Rsh", "\u21B2": "\\Lsh", "\u21B1": "\\Rsh", "\u21B0": "\\Lsh", "\u21AF": "\\swarrow", "\u21AE": "", "\u21AD": "\\leftrightsquigarrow", "\u21AC": "\\looparrowright", "\u21AB": "\\looparrowleft", "\u21AA": "\\hookrightarrow", "\u21A9": "\\hookleftarrow", "\u21A8": "\\underline{\\updownarrow}", "\u21A7": "\\downarrow", "\u21A6": "\\mapsto", "\u21A5": "\\uparrow", "\u21A4": "\\leftarrowtail", "\u21A3": "\\rightarrowtail", "\u21A2": "\\leftarrowtail", "\u21A1": "\\downarrow", "\u21A0": "\\twoheadrightarrow", "\u219F": "\\uparrow", "\u219E": "\\twoheadleftarrow", "\u219D": "\\nearrow", "\u219C": "\\nwarrow", "\u219A": "", "\u2199": "\\swarrow", "\u2198": "\\searrow", "\u2197": "\\nearrow", "\u2196": "\\nwarrow", "\u2195": "\\updownarrow", "\u2194": "\\leftrightarrow", "\u2193": "\\downarrow", "\u2192": "\\rightarrow", "\u2191": "\\uparrow", "\u2190": "\\leftarrow", "|||": "\\left|||\\right.", "||": "\\left\\|\\right.", "|": "\\mid", "\u2AFE": "", "\u2AFD": "//", "\u2AFB": "///", "\u2AFA": "", "\u2AF9": "", "\u2AF8": "", "\u2AF7": "", "\u2AF6": "\\vdots", "\u2AF5": "", "\u2AF4": "", "\u2AF3": "", "\u2AF2": "\\nparallel", "\u2AF1": "", "\u2AF0": "", "\u2AEF": "", "\u2AEE": "\\bcancel{\\mid}", "\u2AED": "", "\u2AEC": "", "\u2AEB": "", "\u2AEA": "", "\u2AE9": "", "\u2AE8": "\\underline{\\perp}", "\u2AE7": "\\overline{\\top}", "\u2AE6": "", "\u2AE5": "", "\u2AE4": "", "\u2AE3": "", "\u2AE2": "", "\u2AE1": "", "\u2AE0": "\\perp", "\u2ADF": "\\top", "\u2ADE": "\\dashv", "\u2ADD\u0338": "", "\u2ADD": "", "\u2ADB": "\\pitchfork", "\u2ADA": "", "\u2AD9": "", "\u2AD8": "", "\u2AD7": "", "\u2AD6": "", "\u2AD5": "", "\u2AD4": "", "\u2AD3": "", "\u2AD2": "", "\u2AD1": "", "\u2AD0": "", "\u2ACF": "", "\u2ACE": "", "\u2ACD": "", "\u2ACC": "\\underset{\\neq}{\\supset}", "\u2ACB": "\\underset{\\neq}{\\subset}", "\u2ACA": "\\underset{\\approx}{\\supset}", "\u2AC9": "\\underset{\\approx}{\\subset}", "\u2AC8": "\\underset{\\sim}{\\supset}", "\u2AC7": "\\underset{\\sim}{\\subset}", "\u2AC6": "\\supseteqq", "\u2AC5": "\\subseteqq", "\u2AC4": "\\dot{\\supseteq}", "\u2AC3": "\\dot{\\subseteq}", "\u2AC2": "\\underset{\\times}{\\supset}", "\u2AC1": "\\underset{\\times}{\\subset}", "\u2AC0": "\\underset{+}{\\supset}", "\u2ABF": "\\underset{+}{\\subset}", "\u2ABE": "", "\u2ABD": "", "\u2ABC": "\\gg ", "\u2ABB": "\\ll", "\u2ABA": "\\underset{\\cancel{\\approx}}{\\succ}", "\u2AB9": "\\underset{\\cancel{\\approx}}{\\prec}", "\u2AB8": "\\underset{\\approx}{\\succ}", "\u2AB7": "\\underset{\\approx}{\\prec}", "\u2AB6": "\\underset{\\cancel{=}}{\\succ}", "\u2AB5": "\\underset{\\cancel{=}}{\\prec}", "\u2AB4": "\\underset{=}{\\succ}", "\u2AB3": "\\underset{=}{\\prec}", "\u2AB2": "", "\u2AB1": "", "\u2AAE": "", "\u2AAD": "\\underline{\\hcancel{>}}", "\u2AAC": "\\underline{\\hcancel{>}}", "\u2AAB": "\\hcancel{>}", "\u2AAA": "\\hcancel{<}", "\u2AA9": "", "\u2AA8": "", "\u2AA7": "\\vartriangleright", "\u2AA6": "\\vartriangleleft", "\u2AA5": "><", "\u2AA4": "><", "\u2AA3": "\\underline{\\ll}", "\u2AA2\u0338": "\\cancel{\\gg}", "\u2AA2": "\\gg", "\u2AA1\u0338": "\\cancel{\\ll}", "\u2AA1": "\\ll", "\u2AA0": "\\overset{\\sim}{\\geqq}", "\u2A9F": "\\overset{\\sim}{\\leqq}", "\u2A9E": "\\overset{\\sim}{>}", "\u2A9D": "\\overset{\\sim}{<}", "\u2A9C": "", "\u2A9B": "", "\u2A9A": "\\overset{=}{>}", "\u2A99": "\\overset{=}{<}", "\u2A98": "", "\u2A97": "", "\u2A96": "", "\u2A95": "", "\u2A94": "", "\u2A93": "", "\u2A92": "\\underset{=}{\\gtrless}", "\u2A91": "\\underset{=}{\\lessgtr}", "\u2A90": "\\underset{<}{\\gtrsim}", "\u2A8F": "\\underset{>}{\\lesssim}", "\u2A8E": "\\underset{\\simeq}{>}", "\u2A8D": "\\underset{\\simeq}{<}", "\u2A8C": "\\gtreqqless", "\u2A8B": "\\lesseqqgtr", "\u2A8A": "\\underset{\\cancel{\\approx}}{>}", "\u2A89": "\\underset{\\approx}{<}", "\u2A86": "\\underset{\\approx}{>}", "\u2A85": "\\underset{\\approx}{<}", "\u2A84": "", "\u2A83": "", "\u2A82": "", "\u2A81": "", "\u2A80": "", "\u2A7F": "", "\u2A7E\u0338": "\\bcancel{\\geq}", "\u2A7E": "\\geq", "\u2A7D\u0338": "\\bcancel{\\leq}", "\u2A7D": "\\leq", "\u2A7C": "", "\u2A7B": "", "\u2A7A": "", "\u2A79": "", "\u2A78": "\\overset{\\dots}{\\equiv}", "\u2A77": "", "\u2A76": "===", "\u2A75": "==", "\u2A74": "::=", "\u2A73": "", "\u2A72": "\\underset{=}{+}", "\u2A71": "\\overset{=}{+}", "\u2A70": "\\overset{\\approx}{=}", "\u2A6F": "\\overset{\\wedge}{=}", "\u2A6E": "\\overset{*}{=}", "\u2A6D": "\\dot{\\approx}", "\u2A6C": "", "\u2A6B": "", "\u2A6A": "\\dot{\\sim}", "\u2A69": "", "\u2A68": "", "\u2A67": "\\dot{\\equiv}", "\u2A66": "\\underset{\\cdot}{=}", "\u2A65": "", "\u2A64": "", "\u2A63": "\\underset{=}{\\vee}", "\u2A62": "\\overset{=}{\\vee}", "\u2A61": "ul(vv)", "\u2A60": "\\underset{=}{\\wedge}", "\u2A5F": "\\underline{\\wedge}", "\u2A5E": "\\overset{=}{\\wedge}", "\u2A5D": "\\hcancel{\\vee}", "\u2A5C": "\\hcancel{\\wedge}", "\u2A5B": "", "\u2A5A": "", "\u2A59": "", "\u2A58": "\\vee", "\u2A57": "\\wedge", "\u2A56": "", "\u2A55": "", "\u2A54": "", "\u2A53": "", "\u2A52": "\\dot{\\vee}", "\u2A51": "\\dot{\\wedge}", "\u2A50": "", "\u2A4F": "", "\u2A4E": "", "\u2A4D": "\\overline{\\cap}", "\u2A4C": "\\overline{\\cup}", "\u2A4B": "", "\u2A4A": "", "\u2A49": "", "\u2A48": "", "\u2A47": "", "\u2A46": "", "\u2A45": "", "\u2A44": "", "\u2A43": "\\overline{\\cap}", "\u2A42": "\\overline{\\cup}", "\u2A41": "", "\u2A40": "", "\u2A3E": "", "\u2A3D": "\\llcorner", "\u2A3C": "\\lrcorner", "\u2A3B": "", "\u2A3A": "", "\u2A39": "", "\u2A38": "", "\u2A37": "", "\u2A36": "\\hat{\\otimes}", "\u2A35": "", "\u2A34": "", "\u2A33": "", "\u2A32": "\\underline{\\times}", "\u2A31": "\\underline{\\times}", "\u2A30": "\\dot{\\times}", "\u2A2E": "\\bigodot", "\u2A2D": "\\bigodot", "\u2A2C": "", "\u2A2B": "", "\u2A2A": "", "\u2A29": "", "\u2A28": "", "\u2A27": "", "\u25FB": "\\Box", "\u2A26": "\\underset{\\sim}{+}", "\u2A25": "\\underset{\\circ}{+}", "\u2A24": "\\overset{\\sim}{+}", "\u2A23": "\\hat{+}", "\u2A22": "\\dot{+}", "\u2A21": "\\upharpoonright", "\u2A20": ">>", "\u2A1F": "", "\u2A1E": "\\triangleleft", "\u2A1D": "\\bowtie", "\u29FF": "", "\u29FE": "+", "\u29FB": "\\hcancel{|||}", "\u29FA": "\\hcancel{||}", "\u29F9": "\\backslash", "\u29F8": "/", "\u29F7": "hcancel{\backslash}", "\u29F6": "", "\u29F5": "\\backslash", "\u29F2": "\\Phi", "\u29F1": "", "\u29F0": "", "\u29EE": "", "\u29ED": "", "\u29EC": "", "\u29EB": "\\lozenge", "\u29EA": "", "\u29E9": "", "\u29E8": "", "\u29E7": "\\ddagger", "\u29E2": "\\sqcup\\sqcup", "\u29E1": "", "\u29E0": "\\square", "\u29DE": "", "\u29DD": "", "\u29DC": "", "\u29DB": "\\{\\{", "\u29D9": "\\{", "\u29D8": "\\}", "\u29D7": "", "\u29D6": "", "\u29D5": "\\bowtie", "\u29D4": "\\bowtie", "\u29D3": "\\bowtie", "\u29D2": "\\bowtie", "\u29D1": "\\bowtie", "\u29D0\u0338": "| \\not\\triangleright", "\u29D0": "| \\triangleright", "\u29CF\u0338": "\\not\\triangleleft |", "\u29CF": "\\triangleleft |", "\u29CE": "", "\u29CD": "\\triangle", "\u29CC": "", "\u29CB": "\\underline{\\triangle}", "\u29CA": "\\dot{\\triangle}", "\u29C9": "", "\u29C8": "\\boxed{\\circ}", "\u29C7": "\\boxed{\\circ}", "\u29C6": "\\boxed{\\rightarrow}", "\u29C5": "\\bcancel{\\square}", "\u29C4": "\\cancel{\\square}", "\u29C3": "\\odot", "\u29C2": "\\odot", "\u29BF": "\\odot", "\u29BE": "\\odot", "\u29BD": "\\varnothing", "\u29BC": "\\oplus", "\u29BB": "\\otimes", "\u29BA": "", "\u29B9": "\\varnothing", "\u29B8": "\\varnothing", "\u29B7": "\\ominus", "\u29B6": "\\ominus", "\u29B5": "\\ominus", "\u29B4": "\\vec{\\varnothing}", "\u29B3": "\\vec{\\varnothing}", "\u29B2": "\\dot{\\varnothing}", "\u29B1": "\\overline{\\varnothing}", "\u29B0": "\\varnothing", "\u29AF": "\\measuredangle", "\u29AE": "\\measuredangle", "\u29AD": "\\measuredangle", "\u29AC": "\\measuredangle", "\u29AB": "\\measuredangle", "\u29AA": "\\measuredangle", "\u29A9": "\\measuredangle", "\u29A8": "\\measuredangle", "\u29A7": "", "\u29A6": "", "\u29A5": "", "\u29A4": "", "\u29A3": "\\ulcorner", "\u29A2": "\\measuredangle", "\u29A1": "\\not\\lor", "\u29A0": "\\bcancel{>}", "\u2982": ":", "\u2981": "\\cdot", "\u2758": "\\mid", "\u25B2": "\\bigtriangleup", "\u22FF": "\\Epsilon", "\u22FE": "\\overline{\\ni}", "\u22FD": "\\overline{\\ni}", "\u22FC": "\\in", "\u22FB": "\\in", "\u22FA": "\\in", "\u22F9": "\\underline{\\in}", "\u22F8": "\\underline{\\in}", "\u22F7": "\\overline{\\in}", "\u22F6": "\\overline{\\in}", "\u22F5": "\\dot{\\in}", "\u22F4": "\\in", "\u22F3": "\\in", "\u22F2": "\\in", "\u22F0": "\\ddots", "\u0589": ":", "\u22E9": "\\underset{\\sim}{\\succ}", "\u22E8": "\\underset{\\sim}{\\prec}", "\u22E7": "\\underset{\\not\\sim}{>}", "\u22E6": "\\underset{\\not\\sim}{<}", "\u22E5": "\\not\\sqsupseteq", "\u22E4": "\\not\\sqsubseteq", "\u22E3": "\\not\\sqsupseteq", "\u22E2": "\\not\\sqsubseteq", "\u22E1": "\\nsucc", "\u22E0": "\\nprec", "\u22DF": "\\succ", "\u22DE": "\\prec", "\u22DD": "\\overline{>}", "\u22DC": "\\overline{<}", "\u22DB": "\\underset{>}{\\leq}", "\u22DA": "\\underset{<}{\\geq}", "\u22D5": "\\#", "\u22D3": "\\cup", "\u22D2": "\\cap", "\u22D1": "\\supset", "\u22D0": "\\subset", "\u22CF": "\\wedge", "\u22CE": "\\vee", "\u22CD": "\\simeq", "\u22C8": "\\Join", "\u22C7": "\\ast", "\u22C6": "\\star", "\u22C4": "\\diamond", "\u22BF": "\\triangle", "\u22BE": "\\measuredangle", "\u22BD": "\\overline{\\lor}", "\u22BC": "\\overline{\\land}", "\u22BB": "\\underline{\\lor}", "\u22BA": "\\top", "\u571F": "\\pm", "\u5341": "+", "\u22B9": "", "\u22B7": "\\circ\\multimap", "\u22B6": "\\circ\\multimap", "\u22B3": "\\triangleright", "\u22B2": "\\triangleleft", "\u22B1": "\\succ", "\u22B0": "\\prec", "\u22AB": "|\\models", "\u22AA": "|\\models", "\u22A7": "\\models", "\u22A6": "\\vdash", "\u229D": "\\ominus", "\u229C": "\\ominus", "\u229B": "\\odot", "\u229A": "\\odot", "\u2294": "\\sqcup", "\u2293": "\\sqcap", "\u2292": "\\sqsupseteq", "\u2291": "\\sqsubseteq", "\u2290\u0338": "\\not\\sqsupset", "\u2290": "\\sqsupset", "\u228F\u0338": "\\not\\sqsubset", "\u228F": "\\sqsubset", "\u228E": "\\cup", "\u228D": "\\cup", "\u228C": "\\cup", "\u227F\u0338": "\\not\\succsim", "\u227F": "\\succsim", "\u227E": "\\precsim", "\u2279": "\\not\\overset{>}{<}", "\u2278": "\\not\\overset{>}{<}", "\u2277": "\\overset{>}{<}", "\u2276": "\\overset{<}{>}", "\u2275": "\\not\\geg", "\u2274": "\\not\\leq", "\u2273": "\\geg", "\u2272": "\\leq", "\u226C": "", "\u2267": "\\geqq", "\u2266\u0338": "\\not\\leq", "\u2266": "\\leq", "\u2263": "\\overset{=}{=} ", "\u225E": "\\overset{m}{=} ", "\u225D": "\\overset{def}{=}", "\u2258": "=", "\u2256": "=", "\u2255": "=:", "\u2253": "\\doteq", "\u2252": "\\doteq", "\u2251": "\\doteq", "\u2250": "\\doteq", "\u224F\u0338": "", "\u224F": "", "\u224E\u0338": "", "\u224E": "", "\u224C": "\\approx", "\u224B": "\\approx", "\u224A": "\\approx", "\u2242\u0338": "\\neq", "\u2242": "=", "\u223F": "\\sim", "\u223E": "\\infty", "\u223D\u0331": "\\sim", "\u223D": "\\sim", "\u223B": "\\sim", "\u223A": ":-:", "\u2239": "-:", "\u2238": "\\bot", "\u2237": "::", "\u2236": ":", "\u2223": "\\mid", "\u221F": "\\llcorner", "\u2218": "\\circ", "\u2217": "*", "\u2215": "/", "\u220E": "\\square", "\u220D": "\\ni", "\u220A": "\\in", "\u2206": "\\Delta", "\u2044": "/", "\u2AB0\u0338": "\\nsucceq", "\u2AB0": "\\succeq", "\u2AAF\u0338": "\\npreceq", "\u2AAF": "\\preceq", "\u2A88": "\\ngeqslant", "\u2A87": "\\nleqslant", "\u29F3": "\\Phi", "\u29E6": "\\models", "\u29E5": "\\not\\equiv", "\u29E4": "\\approx\\neq", "\u29E3": "\\neq", "\u29C1": "\\circle", "\u29C0": "\\circle", "\u25E6": "\\circle", "\u25D7": "\\circle", "\u25D6": "\\circle", "\u25CF": "\\circle", "\u25CE": "\\circledcirc", "\u25CD": "\\circledcirc", "\u25CC": "\\circledcirc", "\u25C9": "\\circledcirc", "\u25C8": "\\diamond", "\u25C7": "\\diamond", "\u25C6": "\\diamond", "\u25C5": "\\triangleleft", "\u25C4": "\\triangleleft", "\u25C3": "\\triangleleft", "\u25C2": "\\triangleleft", "\u25C1": "\\triangleleft", "\u25C0": "\\triangleleft", "\u25BF": "\\triangledown", "\u25BE": "\\triangledown", "\u25BD": "\\triangledown", "\u25BC": "\\triangledown", "\u25B9": "\\triangleright", "\u25B8": "\\triangleright", "\u25B7": "\\triangleright", "\u25B6": "\\triangleright", "\u25B5": "\\triangle", "\u25B4": "\\triangle", "\u25B3": "\\triangle", "\u25B1": "\\square", "\u25B0": "\\blacksquare", "\u25AF": "\\square", "\u25AE": "\\blacksquare", "\u25AD": "\\square", "\u25AB": "\\square", "\u25AA": "\\square", "\u25A1": "\\square", "\u25A0": "\\blacksquare", "\u22ED": "\\not\\triangleright", "\u22EC": "\\not\\triangleleft", "\u22EB": "\\not\\triangleright", "\u22EA": "\\not\\triangleleft", "\u22D9": "\\ggg", "\u22D8": "\\lll", "\u22D7": "*>", "\u22D6": "<*", "\u22D4": "\\pitchfork", "\u22CC": "", "\u22CB": "\\bowtie", "\u22CA": "\\ltimes", "\u22C9": "\\rtimes", "\u22B5": "\\triangleright", "\\triangleleft": "", "\u22A5": "\\bot", "\u2281": "\\nsucc", "\u2280": "\\preceq", "\u227D": "\\succeq", "\u227C": "\\preceq", "\u227B": "\\succ", "\u227A": "\\prec", "\u2271": "\\geq/", "\u2270": "\\leq/", "\u226D": "\\neq", "\u226B\u0338": "\\not\\gg", "\u226B": "\\gg", "\u226A\u0338": "\\not\\ll", "\u226A": "\\ll", "\u2269": "\\ngeqslant", "\u2268": "\\nleqslant", "\u2261": "\\equiv", "\u225F": "\\doteq", "\u225C": "\\triangleq", "\u225B": "\\doteq", "\u225A": "\\triangleq", "\u2259": "\\triangleq", "\u2257": "\\doteq", "\u2254": ":=", "\u224D": "\\asymp", "\u2247": "\\ncong", "\u2246": "\\ncong", "\u2245": "\\cong", "\u2244": "\\not\\simeq", "\u2243": "\\simeq", "\u2241": "\\not\\sim", "\u2226": "\\not\\parallel", "\u2225": "\\parallel", "\u2224": "\\not|", "\u221D": "\\propto", "==": "==", "=": "=", ":=": ":=", "/=": "=", "-=": "-=", "+=": "+=", "*=": "*=", "!=": "!=", "\u2260": "\\neq", "\u2262": "\\equiv /", "\u2249": "\\approx /", "\u223C": "\\sim", "\u2248": "\\approx", "\u226E": "</", "<": "<", "\u226F": ">/", ">=": ">=", ">": ">", "\u2265": "\\geq", "\u2264": "\\leq", "<=": "<=", "\u228B": "\\supsetneq", "\u228A": "\\subsetneq", "\u2289": "\\nsupseteq", "\u2288": "\\nsubseteq", "\u2287": "\\supseteq", "\u2286": "\\subseteq", "\u2285": "\\not\\supset", "\u2284": "\\not\\subset", "\u2283\u20D2": "\\supset |", "\u2283": "\\supset", "\u2282\u20D2": "\\subset |", "\u2282": "\\subset", "\u220C": "\\not\\in", "\u2209": "\\notin", "\u2208": "\\in", "\u2201": "C", "\u2204": "\\nexists", "\u2203": "\\exists", "\u2200": "\\forall", "\u2227": "\\land", "&&": "\\&\\&", "\u2228": "\\lor", "\u22AF": "\\cancel{\\vDash}", "\u22AE": "\\cancel{\\Vdash}", "\u22AD": "\\nvDash", "\u22AC": "\\nvDash", "\u22A9": "\\Vdash", "\u22A8": "\\vDash", "\u22A4": "\\top", "\u22A3": "\\dashv", "\u22A2": "\\vdash", "\u220B": "\\ni", "\u22F1": "\\ddots", "\u22EF": "\\hdots", "\u22EE": "\\vdots", "\u03F6": "\\ni", ":": ":", "...": "\\cdots", "..": "..", "->": "->", "\u2235": "\\because", "\u2234": "\\therefore ", "\u2063": "", ",": ",", ";": ";", "\u29FD": "\\}", "\u29FC": "\\{", "\u2998": "\\]", "\u2997": "\\[", "\u2996": "\\ll", "\u2995": "\\gg", "\u2994": "\\gg", "\u2993": "\\ll", "\u2992": "\\gg", "\u2991": "\\ll", "\u2990": "\\]", "\u298F": "\\]", "\u298E": "\\]", "\u298D": "\\[", "\u298C": "\\[", "\u298B": "\\]", "\u298A": "\\triangleright", "\u2989": "\\triangleleft", "\u2988": "|\\)", "\u2987": "\\(|", "\u2986": "|\\)", "\u2985": "\\(\\(", "\u2984": "|\\}", "\u2983": "\\{|", "\u2980": "\\||", "\u27EF": "\\left. \\right]", "\u27EE": "\\left[ \\right.", "\u27ED": "\\left. \\right]]", "\u27EC": "\\left[[ \\right.", "\u27EB": "\\gg", "\u27EA": "\\ll", "\u27E7": "\\)|", "\u27E6": "\\(|", "\u2773": "\\left.\\right)", "\u2772": "\\left(\\right.", "\u232A": "\\rangle", "\u2329": "\\langle", "\u230B": "\\rfloor", "\u230A": "\\lfloor", "\u2309": "\\rceil", "\u2308": "\\lceil", "\u2016": "\\parallel", "}": "\\left.\\right\\}", "{": "\\left\\{\\right.", "]": "\\left]\\right.", "[": "\\left[\\right.", ")": "\\left.\\right)", "(": "\\left(\\right.", "\u201D": '\\"', "\u201C": "\\text{``}", "\u2019": "'", "\u2018": "`", "\u03B1": "\\alpha", "\u03B2": "\\beta", "\u03B3": "\\gamma", "\u0393": "\\Gamma", "\u03B4": "\\delta", "\u0394": "\\Delta", "\u03F5": "\\epsilon", "\u03B6": "\\zeta", "\u03B7": "\\eta", "\u03B8": "\\theta", "\u0398": "\\Theta", "\u03B9": "\\iota", "\u03BA": "\\kappa", "\u03BB": "\\lambda", "\u03BD": "\\nu", "\u03BF": "\\omicron", "\u03C0": "\\pi", "\u03A0": "\\Pi", "\u03C1": "\\rho", "\u03C3": "\\sigma", "\u03A3": "\\Sigma", "\u03C4": "\\tau", "\u03C5": "\\upsilon", "\u03A5": "\\Upsilon", "\u03D5": "\\phi", "\u03A6": "\\Phi", "\u03C7": "\\chi", "\u03C8": "\\psi", "\u03A8": "\\Psi", "\u03C9": "\\omega", "\u03A9": "\\Omega", "\u2126": "\\Omega", "\u2205": "\\emptyset", "\u27F2": "\\circlearrowleft", "\u27F3": "\\circlearrowright", "\xD7": "\\times", "\xBD": "\\dfrac{1}{2}", "\u03BC": "\\mu", "\u04E8": "\\theta", "\u2713": "\\checkmark", "\u27E9": "\\rangle", "\u27E8": "\\langle", "\xBC": "\\dfrac{1}{4}", "\u2026": "\\ldots", "\u210F": "\\hbar", "\u211C": "\\mathfrak{R}", "\u0472": "\\theta", "\xD8": "\\emptyset", "\u03F1": "\\varrho", "\u0444": "\\phi", "\u2107": "\\varepsilon", T: "T", "\u2219": "\\cdot", "\u03A1": "P", "\u221E": "\\infty", "\u1401": "\\nabla", "\u019E": "\\eta", "\u207A": "^{+}", "\u207B": "^{-}", "\u207C": "^{=}", "\u207D": "^{(}", "\u207E": "^{)}", "\u3017": "\\)|", "\u3016": "\\langle", "\u037E": ";", "\u0D66": "\\circ", "\u2534": "\\perp", "\u2715": "\\times", "\u23BB": "-", "\xBB": "\\gg", "\u2B06": "\\uparrow", "\u2B07": "\\downarrow", "\u2B05": "\\leftarrow", "\u27A1": "\\rightarrow", "\u23BC": "-", "\u239C": "\\mid", "\u23A5": "\\mid", "\u0127": "\\hbar", "\u2B95": "\\rightarrow", "\u30FB": "\\cdot", "\xA6": "\\mid", "\xA3": "\\pounds", "\xA5": "\\yen", "\u2717": "\\times", "\u2714": "\\checkmark", "\u207F": "^{n}", "\xAB": "\\ll", "\u0E40": "\\prime", "\u2020": "\\dagger", "\u2502": "\\mid", $: "\\$", "#": "\\#", "\u2103": "\\text{\\textdegree C}", "\u2109": "\\text{\\textdegree F}", "\u2588": "\\blacksquare", "\u2127": "\\mho", "\u2147": "\\text{e}", "\u027C": "r", "\u2021": "\\ddagger", "\u1F31": "i", "\u03D2": "\\Upsilon", "\u{1D6FF}": "\\delta", "\u02F3": "\\cdot", "\u0473": "\\theta", "\u{1D719}": "\\phi", "\u041F": "\\prod", "\u043E": "o", "\u0452": "\\hbar", "\u0245": "\\Lambda", "\u0964": "\\mid", "\u20AC": "\\euro", "\u1FE1": "\\bar{u}", "\u03C6": "\\varphi", "\u023C": "c", "\u{1D7AE}": "\\epsilon", "\u03A7": "\\mathsf{X}", "\u2099": "_{n}" }, h = { "&#xA0;": "\\textrm{ }", "&#x2203;": "\\exists", "&#x2200;": "\\forall", "&#x21D4;": "\\iff", "&#x21D2;": "=>", "&#xAC;": "\\neg", "&#x2124;": "\\mathbb{Z}", "&#x211D;": "\\mathbb{R}", "&#x211A;": "\\mathbb{Q}", "&#x2115;": "\\mathbb{N}", "&#x2102;": "CC", "&#x25A1;": "\\square", "&#x22C4;": "\\diamond", "&#x25B3;": "\\triangle", "&#x2322;": "\\frown", "&#x2220;": "\\angle", "&#x22F1;": "\\ddots", "&#x22EE;": "\\vdots", "&#x2235;": "\\because", "&#x2234;": "\\therefore", "&#x2135;": "\\aleph", "&#x2205;": "\\oslash", "&#xB1;": "\\pm", "&#x2207;": "\\nabla", "&#x2202;": "\\partial", "&#x222E;": "\\oint", "&#x222B;": "\\int", "&#x22C3;": "\\cup", "&#x222A;": "\\cup", "&#x22C2;": "\\cap", "&#x2229;": "\\cap", "&#x22C1;": "\\vee", "&#x2228;": "\\vee", "&#x22C0;": "\\wedge", "&#x2227;": "\\wedge", "&#x220F;": "\\prod", "&#x2211;": "\\sum", "&#x2299;": "\\bigodot", "&#x2297;": "\\bigoplus", "&#x2295;": "o+", "&#x2218;": "@", "&#x22C8;": "\\bowtie", "&#x22CA;": "\\rtimes", "&#x22C9;": "\\ltimes", "&#xF7;": "\\div", "&#xD7;": "\\times", "\\": "\\backslash", "&#x22C6;": "\\star", "&#x2217;": "\\star", "&#x22C5;": "\\cdot", "&#x3A9;": "\\Omega", "&#x3C9;": "\\omega", "&#x3A8;": "\\Psi", "&#x3C8;": "\\psi", "&#x3C7;": "\\chi", "&#x3C6;": "\\varphi", "&#x3A6;": "\\Phi", "&#x3D5;": "\\phi", "&#x3C5;": "\\upsilon", "&#x3C4;": "\\tau", "&#x3A3;": "\\Sigma", "&#x3C3;": "\\sigma", "&#x3C1;": "\\rho", "&#x3A0;": "\\Pi", "&#x3C0;": "\\pi", "&#x39E;": "\\Xi", "&#x3BE;": "\\xi", "&#x3BD;": "\\nu", "&#x3BC;": "\\mu", "&#x39B;": "\\Lambda", "&#x3BB;": "\\lambda", "&#x3BA;": "\\kappa", "&#x3B9;": "\\iota", "&#x3D1;": "\\vartheta", "&#x398;": "\\Theta", "&#x3B8;": "\\theta", "&#x3B7;": "\\eta", "&#x3B6;": "\\zeta", "&#x25B;": "\\varepsilon", "&#x3B5;": "\\epsilon", "&#x394;": "\\Delta", "&#x3B4;": "\\delta", "&#x393;": "\\Gamma", "&#x3B3;": "\\gamma", "&#x3B2;": "\\beta", "&#x3B1;": "\\alpha", "&#x221E;": "\\infty", "\u202C": "\\text{\\textdir TRT}", "\u200E": "\\text{\\textdir LTR}" }, d = { " ": "\\textrm{ }", "\u2061": "", "\u2062": "", "\u2063": "", "\u2064": "", "\u2203": "\\exists", "\u2200": "\\forall", "\u21D4": "\\iff", "\u21D2": "\\Rightarrow", "\xAC": "\\neg", "\u25A1": "\\square", "\u22C4": "\\diamond", "\u25B3": "\\triangle", "\u2322": "\\frown", "\u2220": "\\angle", "\u22F1": "\\ddots", "\u22EE": "\\vdots", "\u2235": "\\because", "\u2234": "\\therefore", "\u2135": "\\aleph", "\u2205": "\\emptyset", "\xB1": "\\pm", "\u2207": "\\nabla", "\u2202": "\\partial", "\u222E": "\\oint", "\u222B": "\\int", "\u22C3": "\\cup", "\u222A": "\\cup", "\u22C2": "\\cap", "\u2229": "\\cap", "\u22C1": "\\vee", "\u2228": "\\vee", "\u22C0": "\\wedge", "\u2227": "\\wedge", "\u220F": "\\prod", "\u2211": "\\sum", "\u2299": "\\bigodot", "\u2297": "\\bigoplus", "\u2295": "o+", "\u2218": "@", "\u22C8": "\\bowtie", "\u22CA": "\\rtimes", "\u22C9": "\\ltimes", "\xF7": "\\div", "\xD7": "\\times", "\\": "\\backslash", "\u22C6": "\\star", "\u2217": "\\star", "\u22C5": "\\cdot", "\u03A9": "\\Omega", "\u03C9": "\\omega", "\u03A8": "\\Psi", "\u03C8": "\\psi", "\u03C7": "\\chi", "\u03C6": "\\varphi", "\u03A6": "\\Phi", "\u03D5": "\\phi", "\u03C5": "\\upsilon", "\u03C4": "\\tau", "\u03A3": "\\Sigma", "\u03C3": "\\sigma", "\u03C1": "\\rho", "\u03A0": "\\Pi", "\u03C0": "\\pi", "\u039E": "\\Xi", "\u03BE": "\\xi", "\u03BD": "\\nu", "\u03BC": "\\mu", "\u039B": "\\Lambda", "\u03BB": "\\lambda", "\u03BA": "\\kappa", "\u03B9": "\\iota", "\u03D1": "\\vartheta", "\u0398": "\\Theta", "\u03B8": "\\theta", "\u03B7": "\\eta", "\u03B6": "\\zeta", "\u025B": "\\varepsilon", "\u03B5": "\\epsilon", "\u0394": "\\Delta", "\u03B4": "\\delta", "\u0393": "\\Gamma", "\u03B3": "\\gamma", "\u03B2": "\\beta", "\u03B1": "\\alpha", "\u221E": "\\infty", "\u03F5": "\\epsilon", "\xB5": "\\mu", "\xB2": "^{2}", "\u0131": "\\imath", "\u220E": "\\blacksquare", "\u0E21": "\\mathbf{m}", "\u2126": "\\Omega", "\u27F2": "\\circlearrowleft", "\u27F3": "\\circlearrowright", "\u0924": " ", "\xA5": "\\yen", "\u207D": "^{(}", "\u207E": "^{)}", "\xDF": "\\ss", "\u040B": "\\hbar", "\u29B5": "\\ominus", "\u22BF": "\\bigtriangleup", "\u219B'": "\\nrightarrow", "\u2020": "\\dagger", "\u0E40": "\\prime", "\u767D": " ", "\u2FF1": " ", "\u2138": "\\wp", "\uD4F0": " ", "\u207F": "^{n}", "\u2714": "\\checkmark", "\u2717": "\\times", "\xBD": "\\dfrac{1}{2}", "\u04E8": "\\theta", "\u2713": "\\checkmark", "\u27E9": "\\rangle", "\u27E8": "\\langle", "\u2329": "\\langle", "\xBC": "\\dfrac{1}{4}", "\u2026": "\\ldots", "\u210F": "\\hbar", "\u211C": "\\mathfrak{R}", "\u0472": "\\theta", "\xD8": "\\emptyset", "\u03F1": "\\varrho", "\u0444": "\\phi", T: "T", "\u2219": "\\cdot", "\u03A1": "P", "\u1401": "\\nabla", "\u019E": "\\eta", "\u0263": "\\gamma", "\u045B": "\\hbar", "\u0190": "\\varepsilon", "\u2145": "\\_{D}", "\u{1D706}": "\\lambda", "\u3017": "\\rangle", "\u3016": "\\langle", "\u037E": ";", "\u{1D465}": "x", "\u{1D466}": "y", "\u{1D467}": "z", "\u{1D456}": "i", "\u{1D457}": "j", "\u{1D458}": "k", "\u{1D45A}": "m", "\u{1D452}": "e", "\u{1D45F}": "r", "\u0273": "\\eta", "\u{1D6FD}": "\\beta", "\u2375": "\\omega", "\u2118": "\\wp", "\u{1D70B}": "\\pi", "\u0404": "\\epsilon", "\u0454": "\\epsilon", "\u{1D700}": "\\epsilon", "\u043F": "\\pi", "\u039D": "\\nu", "\u0275": "\\theta", "\u{1D713}": "\\psi", "\u03F4": "\\theta", "\u0278": "\\phi", "\u04F6": "\\Gamma", "\u026D": "\\ell", "\u028B": "\\upsilon", "\u{1D6DF}": "\\varphi", "\u236C": "\\theta", "\u0424": "\\Phi", "\u{1D711}": "\\varphi", "\u2148": "i", "\u03BF": "o", "\u01A1": "o", "\u0192": "f", "\u2374": "\\rho", "\u{1F1FD}": "x", "\u{1D45D}": "p", "\u{1D45E}": "q", "\u{1D460}": "s", "\u{1D461}": "t", "\u{1D462}": "u", "\u{1D463}": "v", "\u{1D464}": "w", "\u{1D44E}": "a", "\u{1D44F}": "b", "\u{1D450}": "c", "\u{1D451}": "d", "\u{1D453}": "f", "\u{1D454}": "g", "\u{1D459}": "l", "\u{1D45B}": "n", "\u{1D45C}": "o", "\u{1D500}": "w", "\u{1D69F}": "v", "\u1E41": "m", "\u0D66": "\\circ", "\u2534": "\\perp", "\u2715": "\\times", "\u2223": "\\mid", "\u0553": "\\Phi", "\u239C": "\\mid", "\u0127": "\\hbar", "\u1348": " ", "\u29A8": "\\llbracket", "\u1EBF": "\\hat{e}", "\xA2": "\\cent", "\u2939": "\\downarrow", "\u2938": "\\downarrow", "\u2937": "\\Rsh", "\u2936": "\\Lsh", "\u2935": "\\downarrow", "\u2934": "\\uparrow", "\u2933": "\\rightarrow", "|": "\\mid", "\u23A5": "\\mid", "\u2665": "\\heartsuit", "\u041E": "0", "\u03A5": "Y", "\u0445": "x", "\u{1D4CF}": "z", "\u{1D4CE}": "y", "\u{1D4CD}": "x", "\u0440": "p", "\u0430": "a", "\xA3": "\\pounds", m: "m", "\u{1D6B5}": "\\Xi", "\u24EA": "\\textcircled{0}", "\u2460": "\\textcircled{1}", "\u2461": "\\textcircled{2}", "\u2462": "\\textcircled{3}", "\u2463": "\\textcircled{4}", "\u2464": "\\textcircled{5}", "\u2465": "\\textcircled{6}", "\u2466": "\\textcircled{7}", "\u2467": "\\textcircled{8}", "\u2468": "\\textcircled{9}", "\u2469": "\\textcircled{10}", "\u246A": "\\textcircled{11}", "\u246B": "\\textcircled{12}", "\u246C": "\\textcircled{13}", "\u246D": "\\textcircled{14}", "\u246E": "\\textcircled{15}", "\u246F": "\\textcircled{16}", "\u2470": "\\textcircled{17}", "\u2471": "\\textcircled{18}", "\u2472": "\\textcircled{19}", "\u2473": "\\textcircled{20}", "\u3251": "\\textcircled{21}", "\u3252": "\\textcircled{22}", "\u3253": "\\textcircled{23}", "\u3254": "\\textcircled{24}", "\u3255": "\\textcircled{25}", "\u3256": "\\textcircled{26}", "\u3257": "\\textcircled{27}", "\u3258": "\\textcircled{28}", "\u3259": "\\textcircled{29}", "\u325A": "\\textcircled{30}", "\u325B": "\\textcircled{31}", "\u325C": "\\textcircled{32}", "\u325D": "\\textcircled{33}", "\u325E": "\\textcircled{34}", "\u325F": "\\textcircled{35}", "\u32B1": "\\textcircled{36}", "\u32B2": "\\textcircled{37}", "\u32B3": "\\textcircled{38}", "\u32B4": "\\textcircled{39}", "\u32B5": "\\textcircled{40}", "\u32B6": "\\textcircled{41}", "\u32B7": "\\textcircled{42}", "\u32B8": "\\textcircled{43}", "\u32B9": "\\textcircled{44}", "\u32BA": "\\textcircled{45}", "\u32BB": "\\textcircled{46}", "\u32BC": "\\textcircled{47}", "\u32BD": "\\textcircled{48}", "\u32BE": "\\textcircled{49}", "\u32BF": "\\textcircled{50}", "&": "\\&", "\u2016": "\\parallel", "%": "\\%", "\u201C": "\\text{``}", $: "\\$", "#": "\\#", "\u2103": "\\text{\\textdegree C}", "\u2109": "\\text{\\textdegree F}", "\u2588": "\\blacksquare", "\u2127": "\\mho", "\u230B": "\\rfloor", "\u230A": "\\lfloor", "\u2309": "\\rceil", "\u2308": "\\lceil", "\u2107": "\\varepsilon", "\u2147": "\\text{e}", "\u027C": "r", "\u219B": "\\nrightarrow", "\u02C6": "\\hat{}", "\u203E": "\\overline", "\u2192": "\\rightarrow", "\u2021": "\\ddagger", "\u30FB": "\\cdot", "\u25B1": "\\square", "\u2206": "\\Delta", "\u1F31": "i", "\u2221": "\\angle", "\u03D2": "\\Upsilon", "\u2193": "\\downarrow", "\u2191": "\\uparrow", "\xBB": "\\gg", "\u22A4": "\\top", "\u29F8": "/", "\u{1D6FF}": "\\delta", "\u02F3": "\\cdot", "\u0589": ":", "\u29AA": "\\measuredangle", "\u29A9": "\\measuredangle", "\u29AB": "\\measuredangle", "\u2981": "\\cdot", "\u0473": "\\theta", "\u29A2": "\\measuredangle", "\xB8": ",", "\u23BB": "\\overline", "\u27E6": "\\llbracket", "\u{1D719}": "\\phi", "\u041F": "\\prod", "\u043E": "o", "\u2248": "\\approx", "\u2264": "\\leq", "\u0452": "\\hbar", "\u0245": "\\Lambda", "\u571F": "\\pm", "\u23BC": "-", "\u5341": "+", "\u2260": "\\neq", "\u2190": "\\leftarrow", "\u0964": "\\mid", "\u20AC": "\\euro", "\u02D8": " ", "\u1FE1": "\\bar{u}", "\u2225": "\\parallel", "\u2194": "\\leftrightarrow", "\u221A": "\\sqrt{}", "\u023C": "c", "\u{1D7AE}": "\\epsilon", "\xB7": "\\cdot", "\u29AC": "\\measuredangle", "\u29AE": "\\measuredangle", "\u29AD": "\\measuredangle", "\xAB": "\\ll", "\u03A7": "\\mathsf{X}", "\u2502": "\\mid", "\u232A": "\\rangle", "\u2099": "_{n}", "\u25AB": "\\square", "\u25CF": "\\circle", "\u201D": '\\"' }, m = /* @__PURE__ */ new Set(["||", "\u2016", "\u2225"]), p = ["\\hat", "\\bar", "\\underbrace", "\\overbrace"], f = { "\u2080": "_{0}", "\u2081": "_{1}", "\u2082": "_{2}", "\u2083": "_{3}", "\u2084": "_{4}", "\u2085": "_{5}", "\u2086": "_{6}", "\u2087": "_{7}", "\u2088": "_{8}", "\u2089": "_{9}", "\u2070": "^{0}", "\xB9": "^{1}", "\xB2": "^{2}", "\xB3": "^{3}", "\u2074": "^{4}", "\u2075": "^{5}", "\u2076": "^{6}", "\u2077": "^{7}", "\u2078": "^{8}", "\u2079": "^{9}", "\u207F": "^{n}", "\u2099": "_{n}", "\u24EA": "\\textcircled{0}", "\u2460": "\\textcircled{1}", "\u2461": "\\textcircled{2}", "\u2462": "\\textcircled{3}", "\u2463": "\\textcircled{4}", "\u2464": "\\textcircled{5}", "\u2465": "\\textcircled{6}", "\u2466": "\\textcircled{7}", "\u2467": "\\textcircled{8}", "\u2468": "\\textcircled{9}", "\u2469": "\\textcircled{10}", "\u246A": "\\textcircled{11}", "\u246B": "\\textcircled{12}", "\u246C": "\\textcircled{13}", "\u246D": "\\textcircled{14}", "\u246E": "\\textcircled{15}", "\u246F": "\\textcircled{16}", "\u2470": "\\textcircled{17}", "\u2471": "\\textcircled{18}", "\u2472": "\\textcircled{19}", "\u2473": "\\textcircled{20}", "\u3251": "\\textcircled{21}", "\u3252": "\\textcircled{22}", "\u3253": "\\textcircled{23}", "\u3254": "\\textcircled{24}", "\u3255": "\\textcircled{25}", "\u3256": "\\textcircled{26}", "\u3257": "\\textcircled{27}", "\u3258": "\\textcircled{28}", "\u3259": "\\textcircled{29}", "\u325A": "\\textcircled{30}", "\u325B": "\\textcircled{31}", "\u325C": "\\textcircled{32}", "\u325D": "\\textcircled{33}", "\u325E": "\\textcircled{34}", "\u325F": "\\textcircled{35}", "\u32B1": "\\textcircled{36}", "\u32B2": "\\textcircled{37}", "\u32B3": "\\textcircled{38}", "\u32B4": "\\textcircled{39}", "\u32B5": "\\textcircled{40}", "\u32B6": "\\textcircled{41}", "\u32B7": "\\textcircled{42}", "\u32B8": "\\textcircled{43}", "\u32B9": "\\textcircled{44}", "\u32BA": "\\textcircled{45}", "\u32BB": "\\textcircled{46}", "\u32BC": "\\textcircled{47}", "\u32BD": "\\textcircled{48}", "\u32BE": "\\textcircled{49}", "\u32BF": "\\textcircled{50}", "\xBD": "\\dfrac{1}{2}", "\u2153": "\\dfrac{1}{3}", "\u2154": "\\dfrac{2}{3}", "\xBC": "\\dfrac{1}{4}", "\xBE": "\\dfrac{3}{4}", "\u2155": "\\dfrac{1}{5}", "\u2156": "\\dfrac{2}{5}", "\u2157": "\\dfrac{3}{5}", "\u2158": "\\dfrac{4}{5}", "\u2159": "\\dfrac{1}{6}", "\u215A": "\\dfrac{5}{6}", "\u2150": "\\dfrac{1}{7}", "\u215B": "\\dfrac{1}{8}", "\u215C": "\\dfrac{3}{8}", "\u215D": "\\dfrac{5}{8}", "\u215E": "\\dfrac{7}{8}", "\u2151": "\\dfrac{1}{9}", "\u2152": "\\dfrac{1}{10}" };
  class x {
    convert(e2) {
      if (e2.match(/[a-z0-9]/i)) return e2;
      const t2 = g[e2];
      if (t2) {
        const r3 = this.convertAccentCharToLtX(t2);
        return r3 || e2;
      }
      const r2 = this.convertSpecialCharToLtX(e2);
      return r2 || e2;
    }
    convertAccentCharToLtX(e2) {
      const { char: t2, accent: r2 } = e2, n2 = w[r2];
      return n2 ? `\\${n2}{${t2}}` : null;
    }
    convertSpecialCharToLtX(e2) {
      const t2 = E[e2];
      if (!t2) return null;
      const { letter: r2, fontCmd: n2 } = t2;
      return `\\${n2}{${r2}}`;
    }
  }
  const g = { "\xE1": { char: "a", accent: "\xB4" }, "\xE0": { char: "a", accent: "`" }, "\xE2": { char: "a", accent: "^" }, "\xE3": { char: "a", accent: "~" }, "\xE4": { char: "a", accent: "\xA8" }, "\xE5": { char: "a", accent: "\u02DA" }, "\u0105": { char: "a", accent: "\u02D9" }, "\u0103": { char: "a", accent: "\u02D8" }, "\u01CE": { char: "a", accent: "\u02C7" }, "\u01DF": { char: "a", accent: "\u02C6" }, "\u01FB": { char: "a", accent: "\u02D9" }, "\u01E1": { char: "a", accent: "-" }, "\u0101": { char: "a", accent: "-" }, "\xE9": { char: "e", accent: "\xB4" }, "\xE8": { char: "e", accent: "`" }, "\xEA": { char: "e", accent: "^" }, "\xEB": { char: "e", accent: "\xA8" }, "\u0119": { char: "e", accent: "\u02D9" }, "\u011B": { char: "e", accent: "\u02C7" }, "\u0207": { char: "i", accent: "^" }, "\u0451": { char: "e", accent: "\xA8" }, "\u0113": { char: "e", accent: "-" }, "\xED": { char: "i", accent: "\xB4" }, "\xEC": { char: "i", accent: "`" }, "\xEE": { char: "i", accent: "^" }, "\xEF": { char: "i", accent: "\xA8" }, "\u012F": { char: "i", accent: "\u02D9" }, "\u01D0": { char: "i", accent: "\u02C7" }, "\u0209": { char: "i", accent: "`" }, "\u020B": { char: "i", accent: "\xA8" }, "\u012B": { char: "i", accent: "-" }, "\xF3": { char: "o", accent: "\xB4" }, "\xF2": { char: "o", accent: "`" }, "\xF4": { char: "o", accent: "^" }, "\xF5": { char: "o", accent: "~" }, "\xF6": { char: "o", accent: "\xA8" }, "\u0151": { char: "o", accent: "\u02DD" }, "\u01D2": { char: "o", accent: "\u02C7" }, "\u020D": { char: "o", accent: "`" }, "\u020F": { char: "o", accent: "\xA8" }, "\u022B": { char: "o", accent: "\u02D8" }, "\u022D": { char: "o", accent: "\u02DD" }, "\u022F": { char: "o", accent: "\u02D9" }, "\u014D": { char: "o", accent: "-" }, "\xFA": { char: "u", accent: "\xB4" }, "\xF9": { char: "u", accent: "`" }, "\xFB": { char: "u", accent: "^" }, "\xFC": { char: "u", accent: "\xA8" }, "\u0171": { char: "u", accent: "\u02DD" }, "\u01D4": { char: "u", accent: "\u02C7" }, "\u01D6": { char: "u", accent: "\xA8" }, "\u01D8": { char: "u", accent: "\xA8" }, "\u01DA": { char: "u", accent: "\xA8" }, "\u01DC": { char: "u", accent: "\xA8" }, "\u0215": { char: "u", accent: "`" }, "\u0217": { char: "u", accent: "\xA8" }, "\u016B": { char: "u", accent: "-" }, "\xFD": { char: "y", accent: "\xB4" }, "\u1EF3": { char: "y", accent: "`" }, "\u0177": { char: "y", accent: "^" }, "\xFF": { char: "y", accent: "\xA8" }, "\u0233": { char: "y", accent: "-" }, "\xC1": { char: "A", accent: "\xB4" }, "\xC0": { char: "A", accent: "`" }, "\xC2": { char: "A", accent: "^" }, "\xC3": { char: "A", accent: "~" }, "\xC4": { char: "A", accent: "\xA8" }, "\xC5": { char: "A", accent: "\u02DA" }, "\u212B": { char: "A", accent: "\u02DA" }, "\u0226": { char: "A", accent: "\u02D9" }, "\u0102": { char: "A", accent: "\u02D8" }, "\u01CD": { char: "A", accent: "\u02C7" }, "\u01DE": { char: "A", accent: "\u02DD" }, "\u01FA": { char: "A", accent: "\u02DA" }, "\u01E0": { char: "A", accent: "-" }, "\u0100": { char: "A", accent: "-" }, "\xC9": { char: "E", accent: "\xB4" }, "\xC8": { char: "E", accent: "`" }, "\u0116": { char: "E", accent: "\u02D9" }, "\xCA": { char: "E", accent: "^" }, "\xCB": { char: "E", accent: "\xA8" }, "\u011A": { char: "E", accent: "\u02C7" }, "\u0204": { char: "E", accent: "`" }, "\u0206": { char: "E", accent: "\xA8" }, "\u0112": { char: "E", accent: "-" }, "\xCD": { char: "I", accent: "\xB4" }, "\xCC": { char: "I", accent: "`" }, "\xCE": { char: "I", accent: "^" }, "\xCF": { char: "I", accent: "\xA8" }, "\u012C": { char: "I", accent: "\u02D8" }, "\u01CF": { char: "I", accent: "\u02C7" }, "\u0208": { char: "I", accent: "`" }, "\u020A": { char: "I", accent: "\xA8" }, "\u012A": { char: "I", accent: "-" }, "\xD3": { char: "O", accent: "\xB4" }, "\xD2": { char: "O", accent: "`" }, "\xD4": { char: "O", accent: "^" }, "\xD5": { char: "O", accent: "~" }, "\xD6": { char: "O", accent: "\xA8" }, "\u0150": { char: "O", accent: "\u02DD" }, "\u01D1": { char: "O", accent: "\u02C7" }, "\u020C": { char: "O", accent: "`" }, "\u020E": { char: "O", accent: "\xA8" }, "\u022A": { char: "O", accent: "\u02D8" }, "\u022C": { char: "O", accent: "\u02DD" }, "\u022E": { char: "O", accent: "\u02D9" }, "\u014C": { char: "O", accent: "-" }, "\xDA": { char: "U", accent: "\xB4" }, "\xD9": { char: "U", accent: "`" }, "\xDB": { char: "U", accent: "^" }, "\xDC": { char: "U", accent: "\xA8" }, "\u0170": { char: "U", accent: "\u02DD" }, "\u01D3": { char: "U", accent: "\u02C7" }, "\u01D5": { char: "U", accent: "\xA8" }, "\u0214": { char: "U", accent: "`" }, "\u0216": { char: "U", accent: "\xA8" }, "\u016A": { char: "U", accent: "-" }, "\xDD": { char: "Y", accent: "\xB4" }, "\u1EF2": { char: "Y", accent: "`" }, "\u0176": { char: "Y", accent: "^" }, "\u0178": { char: "Y", accent: "\xA8" }, "\u0232": { char: "Y", accent: "-" }, "\xF1": { char: "n", accent: "~" }, "\xD1": { char: "N", accent: "~" }, "\xE7": { char: "c", accent: "\u02D9" }, "\xC7": { char: "C", accent: "\u02D9" }, "\u1E7D": { char: "v", accent: "~" }, "\u1E7C": { char: "V", accent: "~" }, "\u0135": { char: "j", accent: "^" }, "\u0134": { char: "J", accent: "^" }, "\u017A": { char: "z", accent: "\xB4" }, "\u0179": { char: "Z", accent: "\xB4" }, "\u017B": { char: "Z", accent: "^" }, "\u017C": { char: "z", accent: "^" }, "\u017D": { char: "Z", accent: "\u02C7" }, "\u017E": { char: "z", accent: "\u02C7" }, "\u1E91": { char: "z", accent: "\u02C6" } }, w = { "\xB4": "acute", "`": "grave", "^": "hat", "~": "tilde", "\xA8": "ddot", "\u02DA": "mathring", "\u02D8": "breve", "\u02C7": "check", "\u02DD": "H", "\u02D9": "dot", "-": "bar", "\u02C6": "hat", "\u02DC": "tilde" }, E = { "\u{1D400}": { letter: "A", fontCmd: "mathbf" }, "\u{1D401}": { letter: "B", fontCmd: "mathbf" }, "\u{1D402}": { letter: "C", fontCmd: "mathbf" }, "\u{1D403}": { letter: "D", fontCmd: "mathbf" }, "\u{1D404}": { letter: "E", fontCmd: "mathbf" }, "\u0395": { letter: "E", fontCmd: "mathbf" }, "\u{1D405}": { letter: "F", fontCmd: "mathbf" }, "\u{1D406}": { letter: "G", fontCmd: "mathbf" }, "\u{1D407}": { letter: "H", fontCmd: "mathbf" }, "\u{1D408}": { letter: "I", fontCmd: "mathbf" }, "\u{1D409}": { letter: "J", fontCmd: "mathbf" }, "\u{1D40A}": { letter: "K", fontCmd: "mathbf" }, "\u{1D40B}": { letter: "L", fontCmd: "mathbf" }, "\u{1D40C}": { letter: "M", fontCmd: "mathbf" }, "\u{1D40D}": { letter: "N", fontCmd: "mathbf" }, "\u{1D40E}": { letter: "O", fontCmd: "mathbf" }, "\u{1D40F}": { letter: "P", fontCmd: "mathbf" }, "\u{1D410}": { letter: "Q", fontCmd: "mathbf" }, "\u{1D411}": { letter: "R", fontCmd: "mathbf" }, "\u{1D412}": { letter: "S", fontCmd: "mathbf" }, "\u{1D413}": { letter: "T", fontCmd: "mathbf" }, "\u{1D414}": { letter: "U", fontCmd: "mathbf" }, "\u{1D415}": { letter: "V", fontCmd: "mathbf" }, "\u{1D416}": { letter: "W", fontCmd: "mathbf" }, "\u{1D417}": { letter: "X", fontCmd: "mathbf" }, "\u{1D786}": { letter: "X", fontCmd: "mathbf" }, "\u{1D418}": { letter: "Y", fontCmd: "mathbf" }, "\u{1D419}": { letter: "Z", fontCmd: "mathbf" }, "\u{1D7CE}": { letter: "0", fontCmd: "mathbf" }, "\u{1D7CF}": { letter: "1", fontCmd: "mathbf" }, "\u{1D7D0}": { letter: "2", fontCmd: "mathbf" }, "\u{1D7D1}": { letter: "3", fontCmd: "mathbf" }, "\u{1D7D2}": { letter: "4", fontCmd: "mathbf" }, "\u{1D7D3}": { letter: "5", fontCmd: "mathbf" }, "\u{1D7D4}": { letter: "6", fontCmd: "mathbf" }, "\u{1D7D5}": { letter: "7", fontCmd: "mathbf" }, "\u{1D7D6}": { letter: "8", fontCmd: "mathbf" }, "\u{1D7D7}": { letter: "9", fontCmd: "mathbf" }, "\u{1D434}": { letter: "A", fontCmd: "mathit" }, "\u{1D435}": { letter: "B", fontCmd: "mathit" }, "\u{1D436}": { letter: "C", fontCmd: "mathit" }, "\u{1D437}": { letter: "D", fontCmd: "mathit" }, "\u{1D438}": { letter: "E", fontCmd: "mathit" }, "\u{1D439}": { letter: "F", fontCmd: "mathit" }, "\u{1D43A}": { letter: "G", fontCmd: "mathit" }, "\u{1D43B}": { letter: "H", fontCmd: "mathit" }, "\u{1D43C}": { letter: "I", fontCmd: "mathit" }, "\u0399": { letter: "I", fontCmd: "mathit" }, "\u{1D43D}": { letter: "J", fontCmd: "mathit" }, "\u{1D43E}": { letter: "K", fontCmd: "mathit" }, "\u{1D43F}": { letter: "L", fontCmd: "mathit" }, "\u{1D440}": { letter: "M", fontCmd: "mathit" }, "\u{1D441}": { letter: "N", fontCmd: "mathit" }, "\u{1D442}": { letter: "O", fontCmd: "mathit" }, "\u{1D443}": { letter: "P", fontCmd: "mathit" }, "\u{1D444}": { letter: "Q", fontCmd: "mathit" }, "\u{1D445}": { letter: "R", fontCmd: "mathit" }, "\u{1D446}": { letter: "S", fontCmd: "mathit" }, "\u{1D447}": { letter: "T", fontCmd: "mathit" }, "\u{1D448}": { letter: "U", fontCmd: "mathit" }, "\u{1D449}": { letter: "V", fontCmd: "mathit" }, "\u{1D44A}": { letter: "W", fontCmd: "mathit" }, "\u{1D44B}": { letter: "X", fontCmd: "mathit" }, "\u{1D44C}": { letter: "Y", fontCmd: "mathit" }, "\u{1D44D}": { letter: "Z", fontCmd: "mathit" }, "\u{1D538}": { letter: "A", fontCmd: "mathbb" }, "\u{1D539}": { letter: "B", fontCmd: "mathbb" }, "\u2102": { letter: "C", fontCmd: "mathbb" }, "\u{1D53B}": { letter: "D", fontCmd: "mathbb" }, "\u{1D53C}": { letter: "E", fontCmd: "mathbb" }, "\u{1D53D}": { letter: "F", fontCmd: "mathbb" }, "\u{1D53E}": { letter: "G", fontCmd: "mathbb" }, "\u210D": { letter: "H", fontCmd: "mathbb" }, "\u{1D540}": { letter: "I", fontCmd: "mathbb" }, "\u{1D541}": { letter: "J", fontCmd: "mathbb" }, "\u{1D542}": { letter: "K", fontCmd: "mathbb" }, "\u{1D543}": { letter: "L", fontCmd: "mathbb" }, "\u{1D544}": { letter: "M", fontCmd: "mathbb" }, "\u2115": { letter: "N", fontCmd: "mathbb" }, "\u{1D546}": { letter: "O", fontCmd: "mathbb" }, "\u2119": { letter: "P", fontCmd: "mathbb" }, "\u211A": { letter: "Q", fontCmd: "mathbb" }, "\u211D": { letter: "R", fontCmd: "mathbb" }, "\u{1D54A}": { letter: "S", fontCmd: "mathbb" }, "\u{1D54B}": { letter: "T", fontCmd: "mathbb" }, "\u{1D54C}": { letter: "U", fontCmd: "mathbb" }, "\u{1D54D}": { letter: "V", fontCmd: "mathbb" }, "\u{1D54E}": { letter: "W", fontCmd: "mathbb" }, "\u{1D54F}": { letter: "X", fontCmd: "mathbb" }, "\u{1D550}": { letter: "Y", fontCmd: "mathbb" }, "\u2124": { letter: "Z", fontCmd: "mathbb" }, "\u{1D7D8}": { letter: "0", fontCmd: "mathbb" }, "\u{1D7D9}": { letter: "1", fontCmd: "mathbb" }, "\u{1D7DA}": { letter: "2", fontCmd: "mathbb" }, "\u{1D7DB}": { letter: "3", fontCmd: "mathbb" }, "\u{1D7DC}": { letter: "4", fontCmd: "mathbb" }, "\u{1D7DD}": { letter: "5", fontCmd: "mathbb" }, "\u{1D7DE}": { letter: "6", fontCmd: "mathbb" }, "\u{1D7DF}": { letter: "7", fontCmd: "mathbb" }, "\u{1D7E0}": { letter: "8", fontCmd: "mathbb" }, "\u{1D7E1}": { letter: "9", fontCmd: "mathbb" }, "\u{1D49C}": { letter: "A", fontCmd: "mathcal" }, "\u{1D4D0}": { letter: "A", fontCmd: "mathcal" }, "\u212C": { letter: "B", fontCmd: "mathcal" }, "\u{1D49E}": { letter: "C", fontCmd: "mathcal" }, "\u{1D49F}": { letter: "D", fontCmd: "mathcal" }, "\u{1D4D3}": { letter: "D", fontCmd: "mathcal" }, "\u2130": { letter: "E", fontCmd: "mathcal" }, "\u2131": { letter: "F", fontCmd: "mathcal" }, "\u{1D4D5}": { letter: "F", fontCmd: "mathcal" }, "\u{1D4A2}": { letter: "G", fontCmd: "mathcal" }, "\u210B": { letter: "H", fontCmd: "mathcal" }, "\u2110": { letter: "I", fontCmd: "mathcal" }, "\u{1D4A5}": { letter: "J", fontCmd: "mathcal" }, "\u{1D4A6}": { letter: "K", fontCmd: "mathcal" }, "\u2112": { letter: "L", fontCmd: "mathcal" }, "\u{1D4DB}": { letter: "L", fontCmd: "mathcal" }, "\u2133": { letter: "M", fontCmd: "mathcal" }, "\u{1D4A9}": { letter: "N", fontCmd: "mathcal" }, "\u{1D4AA}": { letter: "O", fontCmd: "mathcal" }, "\u{1D4DE}": { letter: "O", fontCmd: "mathcal" }, "\u{1D4AB}": { letter: "P", fontCmd: "mathcal" }, "\u{1D4AC}": { letter: "Q", fontCmd: "mathcal" }, "\u211B": { letter: "R", fontCmd: "mathcal" }, "\u{1D57D}": { letter: "R", fontCmd: "mathcal" }, "\u211F": { letter: "R", fontCmd: "mathcal" }, "\u{1D4AE}": { letter: "S", fontCmd: "mathcal" }, "\u{1D4AF}": { letter: "T", fontCmd: "mathcal" }, "\u{1D4B0}": { letter: "U", fontCmd: "mathcal" }, "\u{1D4B1}": { letter: "V", fontCmd: "mathcal" }, "\u{1D4B2}": { letter: "W", fontCmd: "mathcal" }, "\u{1D4B3}": { letter: "X", fontCmd: "mathcal" }, "\u{1D4B4}": { letter: "Y", fontCmd: "mathcal" }, "\u{1D4B5}": { letter: "Z", fontCmd: "mathcal" }, "\u{1D504}": { letter: "A", fontCmd: "mathfrak" }, "\u{1D505}": { letter: "B", fontCmd: "mathfrak" }, "\u212D": { letter: "C", fontCmd: "mathfrak" }, "\u{1D507}": { letter: "D", fontCmd: "mathfrak" }, "\u{1D508}": { letter: "E", fontCmd: "mathfrak" }, "\u{1D509}": { letter: "F", fontCmd: "mathfrak" }, "\u{1D50A}": { letter: "G", fontCmd: "mathfrak" }, "\u210C": { letter: "H", fontCmd: "mathfrak" }, "\u2111": { letter: "I", fontCmd: "mathfrak" }, "\u{1D50D}": { letter: "J", fontCmd: "mathfrak" }, "\u{1D50E}": { letter: "K", fontCmd: "mathfrak" }, "\u{1D50F}": { letter: "L", fontCmd: "mathfrak" }, "\u{1D510}": { letter: "M", fontCmd: "mathfrak" }, "\u{1D511}": { letter: "N", fontCmd: "mathfrak" }, "\u{1D512}": { letter: "O", fontCmd: "mathfrak" }, "\u{1D513}": { letter: "P", fontCmd: "mathfrak" }, "\u{1D514}": { letter: "Q", fontCmd: "mathfrak" }, "\u211C": { letter: "R", fontCmd: "mathfrak" }, "\u{1D516}": { letter: "S", fontCmd: "mathfrak" }, "\u{1D517}": { letter: "T", fontCmd: "mathfrak" }, "\u{1D518}": { letter: "U", fontCmd: "mathfrak" }, "\u{1D519}": { letter: "V", fontCmd: "mathfrak" }, "\u{1D51A}": { letter: "W", fontCmd: "mathfrak" }, "\u{1D51B}": { letter: "X", fontCmd: "mathfrak" }, "\u{1D51C}": { letter: "Y", fontCmd: "mathfrak" }, "\u2128": { letter: "Z", fontCmd: "mathfrak" }, "\u{1D5A0}": { letter: "A", fontCmd: "mathsf" }, "\u0391": { letter: "A", fontCmd: "mathsf" }, "\u{1D5A1}": { letter: "B", fontCmd: "mathsf" }, "\u0392": { letter: "B", fontCmd: "mathsf" }, "\u{1D5A2}": { letter: "C", fontCmd: "mathsf" }, "\u{1D5A3}": { letter: "D", fontCmd: "mathsf" }, "\u{1D5A4}": { letter: "E", fontCmd: "mathsf" }, "\u{1D5A5}": { letter: "F", fontCmd: "mathsf" }, "\u{1D5A6}": { letter: "G", fontCmd: "mathsf" }, "\u{1D5A7}": { letter: "H", fontCmd: "mathsf" }, "\u{1D5A8}": { letter: "I", fontCmd: "mathsf" }, "\u{1D5A9}": { letter: "J", fontCmd: "mathsf" }, "\u0237": { letter: "J", fontCmd: "mathsf" }, "\u{1D5AA}": { letter: "K", fontCmd: "mathsf" }, "\u039A": { letter: "K", fontCmd: "mathsf" }, "\u{1D5AB}": { letter: "L", fontCmd: "mathsf" }, "\u{1D5AC}": { letter: "M", fontCmd: "mathsf" }, "\u{1D5AD}": { letter: "N", fontCmd: "mathsf" }, "\u{1D5AE}": { letter: "O", fontCmd: "mathsf" }, "\u{1D5AF}": { letter: "P", fontCmd: "mathsf" }, "\u{1D5B0}": { letter: "Q", fontCmd: "mathsf" }, "\u{1D5B1}": { letter: "R", fontCmd: "mathsf" }, "\u{1D5B2}": { letter: "S", fontCmd: "mathsf" }, "\u{1D5B3}": { letter: "T", fontCmd: "mathsf" }, "\u{1D5B4}": { letter: "U", fontCmd: "mathsf" }, "\u{1D5B5}": { letter: "V", fontCmd: "mathsf" }, "\u{1D5B6}": { letter: "W", fontCmd: "mathsf" }, "\u{1D5B7}": { letter: "X", fontCmd: "mathsf" }, "\u03A7": { letter: "X", fontCmd: "mathsf" }, "\u{1D5B8}": { letter: "Y", fontCmd: "mathsf" }, "\u{1D5B9}": { letter: "Z", fontCmd: "mathsf" }, "\u{1D6A8}": { letter: "A", fontCmd: "mathtt" }, "\u{1D6A9}": { letter: "B", fontCmd: "mathtt" }, "\u{1D6AA}": { letter: "\\Gamma", fontCmd: "mathtt" }, "\u{1D6AB}": { letter: "\\Delta", fontCmd: "mathtt" }, "\u{1D6AC}": { letter: "E", fontCmd: "mathtt" }, "\u{1D6AD}": { letter: "F", fontCmd: "mathtt" }, "\u{1D6AE}": { letter: "G", fontCmd: "mathtt" }, "\u{1D6AF}": { letter: "\\Theta", fontCmd: "mathtt" }, "\u{1D6B0}": { letter: "I", fontCmd: "mathtt" }, "\u{1D6B1}": { letter: "J", fontCmd: "mathtt" }, "\u{1D6B2}": { letter: "\\Lambda", fontCmd: "mathtt" }, "\u{1D6B3}": { letter: "L", fontCmd: "mathtt" }, "\u{1D6B4}": { letter: "M", fontCmd: "mathtt" }, "\u{1D6B5}": { letter: "\\Pi", fontCmd: "mathtt" }, "\u{1D6B6}": { letter: "O", fontCmd: "mathtt" }, "\u{1D6B7}": { letter: "\\Pi", fontCmd: "mathtt" }, "\u{1D6B8}": { letter: "Q", fontCmd: "mathtt" }, "\u{1D6B9}": { letter: "R", fontCmd: "mathtt" }, "\u{1D6BA}": { letter: "S", fontCmd: "mathtt" }, "\u{1D6BB}": { letter: "T", fontCmd: "mathtt" }, "\u{1D6BC}": { letter: "U", fontCmd: "mathtt" }, "\u{1D6BD}": { letter: "\\Phi", fontCmd: "mathtt" }, "\u{1D6BE}": { letter: "W", fontCmd: "mathtt" }, "\u{1D6BF}": { letter: "\\Psi", fontCmd: "mathtt" }, "\u{1D6C0}": { letter: "\\Omega", fontCmd: "mathtt" } };
  class b {
    constructor(e2, t2) {
      this._open = "\\left" + this._toLatexDelimiter(e2), this._close = "\\right" + this._toLatexDelimiter(t2);
    }
    wrap(e2) {
      return new i(this._open, this._close).wrap(e2);
    }
    _toLatexDelimiter(e2) {
      var t2;
      return null !== (t2 = v.get(e2)) && void 0 !== t2 ? t2 : e2;
    }
  }
  const v = new Map([["{", "\\{"], ["}", "\\}"], ...[...m].map((e2) => [e2, "\\|"])]);
  class A {
    constructor(e2) {
      this._separators = e2;
    }
    static join(e2, t2, r2 = "") {
      const n2 = t2.length > 0 ? t2 : void 0 !== r2 ? [r2] : [];
      return new A(n2)._join(e2);
    }
    _join(e2) {
      return e2.reduce((e3, t2, r2, n2) => e3 + t2 + (r2 === n2.length - 1 ? "" : this._get(r2)), "");
    }
    _get(e2) {
      return this._separators[e2] ? this._separators[e2] : this._separators[this._separators.length - 1];
    }
  }
  const C = (e2, t2) => Object.prototype.hasOwnProperty.call(e2, t2) ? e2[t2] : void 0;
  class T {
    constructor(e2) {
      this._value = e2;
    }
    static apply(e2) {
      return new T(e2)._apply();
    }
    _apply() {
      var e2, t2, r2;
      return null !== (r2 = null !== (t2 = null !== (e2 = this._findByCharacter()) && void 0 !== e2 ? e2 : this._findByGlyph()) && void 0 !== t2 ? t2 : this._findByNumber()) && void 0 !== r2 ? r2 : new x().convert(this._value);
    }
    _findByCharacter() {
      return C(h, this._value);
    }
    _findByGlyph() {
      return C(d, this._value);
    }
    _findByNumber() {
      return C(f, this._value);
    }
  }
  class N {
    constructor(e2) {
      this.utf8Converter = new x(), this._mathmlElement = e2;
    }
    convert() {
      const e2 = o(this._mathmlElement.value);
      if (" " === e2) return T.apply(e2);
      const t2 = e2.trim(), r2 = T.apply(t2), n2 = this.utf8Converter.convert(r2);
      return n2 !== r2 ? n2 : this.wrapInMathVariant(r2, this.getMathVariant(this._mathmlElement.attributes));
    }
    getMathVariant(e2) {
      if (e2 && e2.mathvariant) return e2.mathvariant;
    }
    wrapInMathVariant(e2, t2) {
      switch (t2) {
        case "bold":
          return `\\mathbf{${e2}}`;
        case "italic":
          return `\\mathit{${e2}}`;
        case "bold-italic":
          return `\\mathbf{\\mathit{${e2}}}`;
        case "double-struck":
          return `\\mathbb{${e2}}`;
        case "bold-fraktur":
          return `\\mathbf{\\mathfrak{${e2}}}`;
        case "script":
          return `\\mathcal{${e2}}`;
        case "bold-script":
          return `\\mathbf{\\mathcal{${e2}}}`;
        case "fraktur":
          return `\\mathfrak{${e2}}`;
        case "sans-serif":
          return `\\mathsf{${e2}}`;
        case "bold-sans-serif":
          return `\\mathbf{\\mathsf{${e2}}}`;
        case "sans-serif-italic":
          return `\\mathsf{\\mathit{${e2}}}`;
        case "sans-serif-bold-italic":
          return `\\mathbf{\\mathsf{\\mathit{${e2}}}}`;
        case "monospace":
          return `\\mathtt{${e2}}`;
        default:
          return e2;
      }
    }
  }
  class _ {
    constructor(e2) {
      this._value = e2;
    }
    static operate(e2) {
      return new _(e2)._operate();
    }
    _operate() {
      var e2, t2, r2;
      return null !== (r2 = null !== (t2 = null !== (e2 = this._findByCharacter()) && void 0 !== e2 ? e2 : this._findByGlyph()) && void 0 !== t2 ? t2 : this._findByNumber()) && void 0 !== r2 ? r2 : new x().convert(this._value);
    }
    _findByCharacter() {
      return C(c, this._value);
    }
    _findByGlyph() {
      return C(u, this._value);
    }
    _findByNumber() {
      return C(f, this._value);
    }
  }
  class D {
    constructor(e2, t2, r2, n2) {
      this.separators = r2, this.defaultSeparator = n2, this.open = e2 || "(", this.close = t2 || ")";
    }
    apply(e2) {
      const t2 = A.join(e2, this.separators, this.defaultSeparator);
      return new b(this.open, this.close).wrap(t2);
    }
  }
  class y {
    constructor(e2, t2) {
      this.open = e2, this.close = t2;
    }
    wrap(e2) {
      return new b(this.open, this.close).wrap(e2);
    }
    areParentheses() {
      return this._compare("(", ")");
    }
    areSquareBrackets() {
      return this._compare("[", "]");
    }
    areBrackets() {
      return this._compare("{", "}");
    }
    areDivides() {
      return this._compare("|", "|");
    }
    areParallels() {
      return this.open === this.close && m.has(this.open);
    }
    areNotEqual() {
      return this.open !== this.close;
    }
    _compare(e2, t2) {
      return this.open === e2 && this.close === t2;
    }
  }
  class q {
    constructor(e2, t2) {
      this._genericCommand = "matrix", this.separators = new y(e2, t2);
    }
    apply(e2) {
      const t2 = this._command, r2 = `\\begin{${t2}}
${e2.join("")}
\\end{${t2}}`;
      return t2 === this._genericCommand ? this.separators.wrap(r2) : r2;
    }
    get _command() {
      return this.separators.areParentheses() ? "pmatrix" : this.separators.areSquareBrackets() ? "bmatrix" : this.separators.areBrackets() ? "Bmatrix" : this.separators.areDivides() ? "vmatrix" : this.separators.areParallels() ? "Vmatrix" : this.separators.areNotEqual() ? this._genericCommand : "bmatrix";
    }
  }
  class S extends Error {
    constructor(e2, t2, r2, n2 = "exactly") {
      super(`${e2} tag must have ${n2} ${t2} children. It's actually ${r2}`), this.name = "InvalidNumberOfChildrenError";
    }
  }
  class I {
    constructor(e2) {
      this._raw = e2;
    }
    toLaTeX() {
      if (!this._raw) return null;
      const e2 = this._raw.trim().toLowerCase();
      if ("medium" === e2) return null;
      if ("thin" === e2) return M(0.5 * O);
      if ("thick" === e2) return M(2 * O);
      const t2 = e2.match(/^(-?\d*\.?\d+)\s*([a-z%]*)$/);
      if (!t2) return null;
      const r2 = parseFloat(t2[1]), n2 = t2[2];
      return 0 === r2 ? "0pt" : "" === n2 ? 1 === r2 ? null : M(r2 * O) : "px" === n2 ? M(r2 * L) : "%" === n2 ? M(r2 / 100 * O) : R.includes(n2) ? `${r2}${n2}` : null;
    }
  }
  const O = 0.4, L = 0.75, R = ["pt", "pc", "in", "cm", "mm", "em", "ex", "bp", "dd", "cc"];
  function M(e2) {
    return Math.round(1e4 * e2) / 1e4 + "pt";
  }
  class B {
    constructor(e2) {
      this._mathvariant = e2 || "normal";
    }
    apply(e2) {
      return this._commands.reduce((t2, r2, n2) => 0 === n2 ? `${r2}{${e2}}` : `${r2}{${t2}}`, "");
    }
    get _commands() {
      switch (this._mathvariant) {
        case "bold":
          return ["\\textbf"];
        case "italic":
          return ["\\textit"];
        case "bold-italic":
          return ["\\textit", "\\textbf"];
        case "double-struck":
          return ["\\mathbb"];
        case "monospace":
          return ["\\mathtt"];
        case "bold-fraktur":
        case "fraktur":
          return ["\\mathfrak"];
        default:
          return ["\\text"];
      }
    }
  }
  class F {
    constructor(e2) {
      this._table = e2;
    }
    static matches(e2) {
      return new F(e2)._matches();
    }
    _matches() {
      const e2 = new Set(this._columnAlignTokens());
      return e2.has("right") && e2.has("left");
    }
    _columnAlignTokens() {
      const e2 = this._rows(), t2 = e2.reduce((e3, t3) => e3.concat(this._cells(t3)), []);
      return [this._table, ...e2, ...t2].map((e3) => e3.attributes.columnalign).filter((e3) => !!e3).reduce((e3, t3) => e3.concat(t3.trim().split(/\s+/)), []);
    }
    _rows() {
      return this._table.children.filter((e2) => "mtr" === e2.name);
    }
    _cells(e2) {
      return e2.children.filter((e3) => "mtd" === e3.name);
    }
  }
  class k {
    constructor(e2) {
      this._mathmlElement = e2;
    }
    convert() {
      return this._mathmlElement.children.map((e2) => n(e2)).map((e2) => e2.convert()).join(" ");
    }
  }
  class U {
    constructor(e2) {
      this._type = e2;
    }
    apply(e2, t2) {
      return p.includes(t2) ? `${t2}{${e2}}` : `${this._defaultCommand}{${t2}}{${e2}}`;
    }
    get _defaultCommand() {
      return this._type === P.Under ? "\\underset" : "\\overset";
    }
  }
  var P;
  !(function(e2) {
    e2[e2.Under = 0] = "Under", e2[e2.Over = 1] = "Over";
  })(P || (P = {}));
  class H {
    constructor(e2) {
      this._mathmlElement = e2;
    }
    convert() {
      const { name: e2, children: t2 } = this._mathmlElement, r2 = t2.length;
      if (2 !== r2) throw new S(e2, 2, r2);
      const a2 = n(t2[0]).convert(), o2 = n(t2[1]).convert();
      return this._applyCommand(a2, o2);
    }
    _applyCommand(e2, t2) {
      const r2 = this._mathmlElement.name.match(/under/) ? P.Under : P.Over;
      return new U(r2).apply(e2, t2);
    }
  }
  class V {
    constructor(e2) {
      this._element = e2;
    }
    static matches(e2) {
      return new V(e2)._matches();
    }
    _matches() {
      var e2;
      if ("mrow" !== this._element.name) return false;
      const t2 = null !== (e2 = this._element.children) && void 0 !== e2 ? e2 : [];
      return (2 === t2.length || 3 === t2.length) && (this._isOpeningBrace(t2[0]) && this._isTable(t2[1]) && this._isEmptyClosing(t2[2]));
    }
    _isOpeningBrace(e2) {
      return "mo" === e2.name && "{" === e2.value.trim();
    }
    _isTable(e2) {
      return "mtable" === e2.name;
    }
    _isEmptyClosing(e2) {
      return void 0 === e2 || "mo" === e2.name && "" === e2.value.trim();
    }
  }
  class $ {
    constructor() {
      this.name = "void", this.value = "", this.children = [], this.attributes = {};
    }
  }
  class G {
    constructor(e2) {
      this._mathMLElement = null != e2 ? e2 : new $();
    }
    toLatexConverter() {
      const { name: e2 } = this._mathMLElement;
      return new (Y[e2] || k)(this._mathMLElement);
    }
  }
  const Y = { math: class {
    constructor(e2) {
      this._mathmlElement = e2;
    }
    convert() {
      const e2 = this._mathmlElement.children.map((e3) => n(e3)).map((e3) => e3.convert()).join(" ");
      return o(e2);
    }
  }, mi: N, mo: class {
    constructor(e2) {
      this._mathmlElement = e2;
    }
    convert() {
      const e2 = o(this._mathmlElement.value).trim();
      return _.operate(e2);
    }
  }, mn: class {
    constructor(e2) {
      this._mathmlElement = e2;
    }
    convert() {
      const e2 = o(this._mathmlElement.value).trim();
      return C(f, e2) || e2;
    }
  }, msqrt: class {
    constructor(e2) {
      this._mathmlElement = e2;
    }
    convert() {
      return `\\sqrt{${this._mathmlElement.children.map((e2) => n(e2)).map((e2) => e2.convert()).join(" ")}}`;
    }
  }, mfenced: class {
    constructor(e2) {
      this._mathmlElement = e2, this.open = this._mathmlElement.attributes.open || "", this.close = this._mathmlElement.attributes.close || "";
    }
    convert() {
      const e2 = this._mathmlElement.children.map((e3) => n(e3)).map((e3) => e3.convert());
      if (this._isThereRelativeOfName(this._mathmlElement.children, "mtable")) return new q(this.open, this.close).apply(e2);
      const t2 = this._mathmlElement.attributes.separators, r2 = void 0 !== t2, a2 = t2 ? Array.from(t2) : [], o2 = r2 ? "" : ",";
      return new D(this.open, this.close, a2, o2).apply(e2);
    }
    _isThereRelativeOfName(e2, t2) {
      var r2;
      const n2 = [...e2];
      for (; n2.length > 0; ) {
        const e3 = n2.pop();
        if (e3.name === t2) return true;
        n2.push(...null !== (r2 = e3.children) && void 0 !== r2 ? r2 : []);
      }
      return false;
    }
  }, mfrac: class {
    constructor(e2) {
      this._mathmlElement = e2;
    }
    convert() {
      const { children: e2, name: t2 } = this._mathmlElement, r2 = e2.length;
      if (2 !== r2) throw new S(t2, 2, r2);
      const a2 = n(e2[0]).convert(), o2 = n(e2[1]).convert();
      if (this._isBevelled()) return `${this._wrapIfMoreThanOneChar(a2)}/${this._wrapIfMoreThanOneChar(o2)}`;
      const i2 = new I(this._mathmlElement.attributes.linethickness).toLaTeX();
      return null !== i2 ? `\\genfrac{}{}{${i2}}{}{${a2}}{${o2}}` : `\\frac{${a2}}{${o2}}`;
    }
    _wrapIfMoreThanOneChar(e2) {
      return new l().wrapIfMoreThanOneChar(e2);
    }
    _isBevelled() {
      return !!this._mathmlElement.attributes.bevelled;
    }
  }, mroot: class {
    constructor(e2) {
      this._mathmlElement = e2;
    }
    convert() {
      const { name: e2, children: t2 } = this._mathmlElement, r2 = t2.length;
      if (2 !== r2) throw new S(e2, 2, r2);
      const a2 = n(t2[0]).convert();
      return `\\sqrt[${n(t2[1]).convert()}]{${a2}}`;
    }
  }, maction: class {
    constructor(e2) {
      this._mathmlElement = e2;
    }
    convert() {
      const { children: e2 } = this._mathmlElement;
      return this._isToggle() ? e2.map((e3) => n(e3)).map((e3) => e3.convert()).join(" \\Longrightarrow ") : n(e2[0]).convert();
    }
    _isToggle() {
      const { actiontype: e2 } = this._mathmlElement.attributes;
      return "toggle" === e2 || !e2;
    }
  }, menclose: class {
    constructor(e2) {
      this._mathmlElement = e2;
    }
    convert() {
      const e2 = this._mathmlElement.children.map((e3) => n(e3)).map((e3) => e3.convert()).join(" ");
      return "actuarial" === this._notation ? `\\overline{\\left.${e2}\\right|}` : "radical" === this._notation ? `\\sqrt{${e2}}` : ["box", "roundedbox", "circle"].includes(this._notation) ? `\\boxed{${e2}}` : "left" === this._notation ? `\\left|${e2}` : "right" === this._notation ? `${e2}\\right|` : "top" === this._notation ? `\\overline{${e2}}` : "bottom" === this._notation ? `\\underline{${e2}}` : "updiagonalstrike" === this._notation ? `\\cancel{${e2}}` : "downdiagonalstrike" === this._notation ? `\\bcancel{${e2}}` : "updiagonalarrow" === this._notation ? `\\cancelto{}{${e2}}` : ["verticalstrike", "horizontalstrike"].includes(this._notation) ? `\\hcancel{${e2}}` : "madruwb" === this._notation ? `\\underline{${e2}\\right|}` : "phasorangle" === this._notation ? `{\\angle \\underline{${e2}}}` : `\\overline{\\left.\\right)${e2}}`;
    }
    get _notation() {
      return this._mathmlElement.attributes.notation || "longdiv";
    }
  }, merror: class {
    constructor(e2) {
      this._mathmlElement = e2;
    }
    convert() {
      return `\\color{red}{${this._mathmlElement.children.map((e2) => n(e2)).map((e2) => e2.convert()).join(" ")}}`;
    }
  }, mphantom: class {
    constructor(e2) {
      this._mathmlElement = e2;
    }
    convert() {
      return "";
    }
  }, msup: class {
    constructor(e2) {
      this._mathmlElement = e2;
    }
    convert() {
      const { name: e2, children: t2 } = this._mathmlElement, r2 = t2.length;
      if (2 !== r2) throw new S(e2, 2, r2);
      const n2 = t2[0], a2 = t2[1];
      return `${this._handleBaseChild(n2)}^${this._handleExponentChild(a2)}`;
    }
    _handleBaseChild(e2) {
      const t2 = e2.children, r2 = n(e2).convert();
      return t2.length <= 1 ? r2 : new l().wrapIfMoreThanOneChar(r2);
    }
    _handleExponentChild(e2) {
      const t2 = n(e2).convert();
      return new s().wrap(t2);
    }
  }, msub: class {
    constructor(e2) {
      this._mathmlElement = e2;
    }
    convert() {
      const { name: e2, children: t2 } = this._mathmlElement, r2 = t2.length;
      if (2 !== r2) throw new S(e2, 2, r2);
      const n2 = t2[0], a2 = t2[1];
      return `${this._handleBaseChild(n2)}_${this._handleSubscriptChild(a2)}`;
    }
    _handleBaseChild(e2) {
      const t2 = e2.children, r2 = n(e2).convert();
      return t2.length <= 1 ? r2 : new l().wrapIfMoreThanOneChar(r2);
    }
    _handleSubscriptChild(e2) {
      const t2 = n(e2).convert();
      return new s().wrap(t2);
    }
  }, msubsup: class {
    constructor(e2) {
      this._mathmlElement = e2;
    }
    convert() {
      const { name: e2, children: t2 } = this._mathmlElement, r2 = t2.length;
      if (3 !== r2) throw new S(e2, 3, r2);
      const n2 = t2[0], a2 = t2[1], o2 = t2[2];
      return `${this._handleBaseChild(n2)}_${this._handleSubscriptChild(a2)}^${this._handleSuperscriptChild(o2)}`;
    }
    _handleBaseChild(e2) {
      const t2 = e2.children, r2 = n(e2).convert();
      return t2.length <= 1 ? r2 : new l().wrapIfMoreThanOneChar(r2);
    }
    _handleSubscriptChild(e2) {
      const t2 = n(e2).convert();
      return new s().wrap(t2);
    }
    _handleSuperscriptChild(e2) {
      const t2 = n(e2).convert();
      return new s().wrap(t2);
    }
  }, mmultiscripts: class {
    constructor(e2) {
      this._mathmlElement = e2;
    }
    convert() {
      const { name: e2, children: t2 } = this._mathmlElement;
      if (0 === t2.length) throw new S(e2, 1, 0, "at least");
      const r2 = this._baseLatex(t2[0]), { prescripts: n2, postscripts: a2 } = this._splitScripts(t2.slice(1));
      return this._pairsLatex(n2, true) + r2 + this._pairsLatex(a2, false);
    }
    _baseLatex(e2) {
      const t2 = n(e2).convert();
      return "" === t2 ? "{}" : 1 === t2.length ? t2 : `{${t2}}`;
    }
    _splitScripts(e2) {
      const t2 = e2.findIndex((e3) => "mprescripts" === e3.name), r2 = -1 === t2 ? e2 : e2.slice(0, t2), n2 = -1 === t2 ? [] : e2.slice(t2 + 1);
      return { prescripts: this._toPairs(n2), postscripts: this._toPairs(r2) };
    }
    _toPairs(e2) {
      const t2 = [];
      for (let r2 = 0; r2 < e2.length; r2 += 2) t2.push({ sub: this._scriptLatex(e2[r2]), sup: this._scriptLatex(e2[r2 + 1]) });
      return t2;
    }
    _scriptLatex(e2) {
      return void 0 === e2 || "none" === e2.name ? "" : n(e2).convert();
    }
    _pairsLatex(e2, t2) {
      let r2 = "", n2 = !t2;
      for (const t3 of e2) {
        const e3 = (t3.sub ? `_{${t3.sub}}` : "") + (t3.sup ? `^{${t3.sup}}` : "");
        "" !== e3 && (r2 += (n2 ? "" : "{}") + e3, n2 = false);
      }
      return r2;
    }
  }, mtext: class {
    constructor(e2) {
      this._mathmlElement = e2;
    }
    convert() {
      const { attributes: e2, value: t2 } = this._mathmlElement;
      return [...t2].map((e3) => /^[a-zA-Z0-9]$/.test(e3) || " " === e3 ? { value: e3, isAlphanumeric: true } : { value: e3, isAlphanumeric: false }).reduce((e3, t3) => {
        if (t3.isAlphanumeric) {
          const r2 = e3[e3.length - 1];
          if (r2 && r2.isAlphanumeric) return r2.value += t3.value, e3;
        }
        return [...e3, t3];
      }, []).map((t3) => t3.isAlphanumeric ? new B(e2.mathvariant).apply(t3.value) : new N({ name: "mi", attributes: {}, children: [], value: t3.value }).convert()).join("");
    }
  }, munderover: class {
    constructor(e2) {
      this._mathmlElement = e2;
    }
    convert() {
      const { name: e2, children: t2 } = this._mathmlElement, r2 = t2.length;
      if (3 !== r2) throw new S(e2, 3, r2);
      return `${n(t2[0]).convert()}_{${n(t2[1]).convert()}}^{${n(t2[2]).convert()}}`;
    }
  }, mtable: class {
    constructor(e2) {
      this._mathmlElement = e2;
    }
    convert() {
      const e2 = this._mathmlElement.children.map((e3) => n(e3)).map((e3) => e3.convert()).join(" \\\\\n");
      return this._hasFlag("innerTable") ? this._wrap(e2, "matrix") : this._hasFlag("bareTable") ? this._wrap(e2, F.matches(this._mathmlElement) ? "aligned" : "matrix") : e2;
    }
    _wrap(e2, t2) {
      return `\\begin{${t2}}${e2}\\end{${t2}}`;
    }
    _hasFlag(e2) {
      return !!this._mathmlElement.attributes[e2];
    }
  }, mtr: class {
    constructor(e2) {
      this._mathmlElement = e2;
    }
    convert() {
      const e2 = this._mathmlElement.children.map((e3) => n(e3)).map((e3) => e3.convert()).join(" & ");
      return this._mathmlElement.attributes.bareRow ? `\\begin{matrix}${e2}\\end{matrix}` : e2;
    }
  }, mover: H, munder: H, mrow: class {
    constructor(e2) {
      this._mathmlElement = e2;
    }
    convert() {
      return V.matches(this._mathmlElement) ? this._convertAsLinearSystem() : this._mathmlElement.children.map((e2) => n(e2)).map((e2) => e2.convert()).join(" ");
    }
    _convertAsLinearSystem() {
      return `\\begin{cases} ${this._mathmlElement.children[1].children.map((e2) => n(e2)).map((e2) => e2.convert()).join(" \\\\ ")} \\end{cases}`;
    }
  }, mspace: class {
    constructor(e2) {
      this._mathmlElement = e2;
    }
    convert() {
      const { linebreak: e2 } = this._mathmlElement.attributes;
      return "newline" === e2 ? " \\\\ " : " ";
    }
  }, mpadded: k, void: class {
    constructor(e2) {
      this._mathmlElement = e2;
    }
    convert() {
      return "";
    }
  } };
  class X {
    constructor(e2) {
      this._root = e2;
    }
    normalize() {
      const e2 = [this._root];
      for (; e2.length > 0; ) {
        const t2 = e2.pop().children;
        if (!t2 || 0 === t2.length) continue;
        const r2 = new j(t2).pair();
        r2 !== t2 && t2.splice(0, t2.length, ...r2);
        for (const r3 of t2) e2.push(r3);
      }
    }
  }
  class j {
    constructor(e2) {
      this._children = e2;
    }
    pair() {
      const e2 = [], t2 = [];
      let r2 = e2, n2 = false;
      for (const a2 of this._children) {
        const o2 = t2[t2.length - 1];
        if (this._opensFrame(a2, o2)) {
          const e3 = { opener: a2, content: [] };
          t2.push(e3), r2 = e3.content;
          continue;
        }
        if (this._closesFrame(a2, o2)) {
          const o3 = t2.pop();
          r2 = t2.length > 0 ? t2[t2.length - 1].content : e2, r2.push(this._makeFence(o3.opener, a2, o3.content)), n2 = true;
          continue;
        }
        const i2 = this._scriptBaseCloser(a2, o2);
        if (void 0 !== i2) {
          const o3 = t2.pop();
          r2 = t2.length > 0 ? t2[t2.length - 1].content : e2;
          const s2 = this._makeFence(o3.opener, i2, o3.content);
          r2.push(Object.assign(Object.assign({}, a2), { children: [s2, ...a2.children.slice(1)] })), n2 = true;
          continue;
        }
        r2.push(a2);
      }
      if (!n2) return this._children;
      for (const r3 of t2) this._spill(r3, e2);
      return e2;
    }
    _spill(e2, t2) {
      t2.push(e2.opener);
      for (const r2 of e2.content) t2.push(r2);
    }
    _makeFence(e2, t2, r2) {
      return { name: "mfenced", value: "", children: [1 === r2.length ? r2[0] : this._wrapInRow(r2)], attributes: { open: e2.value.trim(), close: t2.value.trim() } };
    }
    _wrapInRow(e2) {
      return { name: "mrow", value: "", children: e2, attributes: {} };
    }
    _scriptBaseCloser(e2, t2) {
      if (void 0 === t2 || !this._isBar(t2.opener)) return;
      if (!Z.has(e2.name) || 0 === e2.children.length) return;
      const r2 = e2.children[0], n2 = "mrow" === r2.name && 1 === r2.children.length ? r2.children[0] : r2;
      return "mo" === n2.name && n2.value.trim() === t2.opener.value.trim() ? n2 : void 0;
    }
    _opensFrame(e2, t2) {
      return !!this._isOpener(e2) || this._isBar(e2) && !this._closesBar(e2, t2);
    }
    _closesFrame(e2, t2) {
      return void 0 !== t2 && (!(!this._isCloser(e2) || !this._isOpener(t2.opener)) || this._closesBar(e2, t2));
    }
    _closesBar(e2, t2) {
      return !(void 0 === t2 || !this._isBar(e2) || !this._isBar(t2.opener)) && t2.opener.value.trim() === e2.value.trim();
    }
    _isOpener(e2) {
      return "mo" === e2.name && z.has(e2.value.trim());
    }
    _isCloser(e2) {
      return "mo" === e2.name && W.has(e2.value.trim());
    }
    _isBar(e2) {
      return "mo" === e2.name && Q.has(e2.value.trim());
    }
  }
  const z = /* @__PURE__ */ new Set(["(", "[", "{"]), W = /* @__PURE__ */ new Set([")", "]", "}"]), Q = /* @__PURE__ */ new Set(["|", ...m]), Z = /* @__PURE__ */ new Set(["msub", "msup", "msubsup"]);
  class J {
    constructor(e2) {
      this._root = e2;
    }
    normalize() {
      const e2 = [{ node: this._root, insideMtable: false, wrapped: false }];
      for (; e2.length > 0; ) {
        const t2 = e2.pop();
        this._annotate(t2), this._pushChildren(t2, e2);
      }
    }
    _annotate({ node: e2, insideMtable: t2, wrapped: r2 }) {
      "mtable" === e2.name && (t2 ? e2.attributes.innerTable = "innerTable" : r2 || (e2.attributes.bareTable = "bareTable")), "mtr" !== e2.name || t2 || (e2.attributes.bareRow = "bareRow");
    }
    _pushChildren({ node: e2, insideMtable: t2, wrapped: r2 }, n2) {
      var a2;
      const o2 = t2 || "mtable" === e2.name, i2 = r2 || "mfenced" === e2.name, s2 = V.matches(e2) ? e2.children[1] : void 0, l2 = null !== (a2 = e2.children) && void 0 !== a2 ? a2 : [];
      for (let e3 = 0; e3 < l2.length; e3++) n2.push({ node: l2[e3], insideMtable: o2, wrapped: i2 || l2[e3] === s2 });
    }
  }
  const K = (e2) => [new X(e2), new J(e2)];
  var ee, te = {}, re = {};
  function ne() {
    if (ee) return re;
    function e2(e3, t3) {
      return void 0 === t3 && (t3 = Object), t3 && "function" == typeof t3.getOwnPropertyDescriptors && (e3 = t3.create(null, t3.getOwnPropertyDescriptors(e3))), t3 && "function" == typeof t3.freeze ? t3.freeze(e3) : e3;
    }
    function t2(e3, t3) {
      return Object.prototype.hasOwnProperty.call(e3, t3);
    }
    ee = 1;
    var r2 = e2({ allowfullscreen: true, async: true, autofocus: true, autoplay: true, checked: true, controls: true, default: true, defer: true, disabled: true, formnovalidate: true, hidden: true, ismap: true, itemscope: true, loop: true, multiple: true, muted: true, nomodule: true, novalidate: true, open: true, playsinline: true, readonly: true, required: true, reversed: true, selected: true });
    var n2 = e2({ area: true, base: true, br: true, col: true, embed: true, hr: true, img: true, input: true, link: true, meta: true, param: true, source: true, track: true, wbr: true });
    var a2 = e2({ script: false, style: false, textarea: true, title: true });
    function o2(e3) {
      return e3 === i2.HTML;
    }
    var i2 = e2({ HTML: "text/html", XML_APPLICATION: "application/xml", XML_TEXT: "text/xml", XML_XHTML_APPLICATION: "application/xhtml+xml", XML_SVG_IMAGE: "image/svg+xml" }), s2 = Object.keys(i2).map(function(e3) {
      return i2[e3];
    });
    var l2 = e2({ HTML: "http://www.w3.org/1999/xhtml", SVG: "http://www.w3.org/2000/svg", XML: "http://www.w3.org/XML/1998/namespace", XMLNS: "http://www.w3.org/2000/xmlns/" });
    return re.assign = function(e3, r3) {
      if (null === e3 || "object" != typeof e3) throw new TypeError("target is not an object");
      for (var n3 in r3) t2(r3, n3) && (e3[n3] = r3[n3]);
      return e3;
    }, re.find = function(e3, r3, n3) {
      if (void 0 === n3 && (n3 = Array.prototype), e3 && "function" == typeof n3.find) return n3.find.call(e3, r3);
      for (var a3 = 0; a3 < e3.length; a3++) if (t2(e3, a3)) {
        var o3 = e3[a3];
        if (r3.call(void 0, o3, a3, e3)) return o3;
      }
    }, re.freeze = e2, re.HTML_BOOLEAN_ATTRIBUTES = r2, re.HTML_RAW_TEXT_ELEMENTS = a2, re.HTML_VOID_ELEMENTS = n2, re.hasDefaultHTMLNamespace = function(e3) {
      return o2(e3) || e3 === i2.XML_XHTML_APPLICATION;
    }, re.hasOwn = t2, re.isHTMLBooleanAttribute = function(e3) {
      return t2(r2, e3.toLowerCase());
    }, re.isHTMLRawTextElement = function(e3) {
      var r3 = e3.toLowerCase();
      return t2(a2, r3) && !a2[r3];
    }, re.isHTMLEscapableRawTextElement = function(e3) {
      var r3 = e3.toLowerCase();
      return t2(a2, r3) && a2[r3];
    }, re.isHTMLMimeType = o2, re.isHTMLVoidElement = function(e3) {
      return t2(n2, e3.toLowerCase());
    }, re.isValidMimeType = function(e3) {
      return s2.indexOf(e3) > -1;
    }, re.MIME_TYPE = i2, re.NAMESPACE = l2, re;
  }
  var ae, oe = {};
  function ie() {
    if (ae) return oe;
    function e2(e3, t3) {
      e3.prototype = Object.create(Error.prototype, { constructor: { value: e3 }, name: { value: e3.name, enumerable: true, writable: t3 } });
    }
    ae = 1;
    var t2 = ne().freeze({ Error: "Error", IndexSizeError: "IndexSizeError", DomstringSizeError: "DomstringSizeError", HierarchyRequestError: "HierarchyRequestError", WrongDocumentError: "WrongDocumentError", InvalidCharacterError: "InvalidCharacterError", NoDataAllowedError: "NoDataAllowedError", NoModificationAllowedError: "NoModificationAllowedError", NotFoundError: "NotFoundError", NotSupportedError: "NotSupportedError", InUseAttributeError: "InUseAttributeError", InvalidStateError: "InvalidStateError", SyntaxError: "SyntaxError", InvalidModificationError: "InvalidModificationError", NamespaceError: "NamespaceError", InvalidAccessError: "InvalidAccessError", ValidationError: "ValidationError", TypeMismatchError: "TypeMismatchError", SecurityError: "SecurityError", NetworkError: "NetworkError", AbortError: "AbortError", URLMismatchError: "URLMismatchError", QuotaExceededError: "QuotaExceededError", TimeoutError: "TimeoutError", InvalidNodeTypeError: "InvalidNodeTypeError", DataCloneError: "DataCloneError", EncodingError: "EncodingError", NotReadableError: "NotReadableError", UnknownError: "UnknownError", ConstraintError: "ConstraintError", DataError: "DataError", TransactionInactiveError: "TransactionInactiveError", ReadOnlyError: "ReadOnlyError", VersionError: "VersionError", OperationError: "OperationError", NotAllowedError: "NotAllowedError", OptOutError: "OptOutError" }), r2 = Object.keys(t2);
    function n2(e3) {
      return "number" == typeof e3 && e3 >= 1 && e3 <= 25;
    }
    function a2(e3, o3) {
      var i3;
      n2(e3) ? (this.name = r2[e3], this.message = o3 || "") : (this.message = e3, this.name = "string" == typeof (i3 = o3) && i3.substring(i3.length - t2.Error.length) === t2.Error ? o3 : t2.Error), Error.captureStackTrace && Error.captureStackTrace(this, a2);
    }
    e2(a2, true), Object.defineProperties(a2.prototype, { code: { enumerable: true, get: function() {
      var e3 = r2.indexOf(this.name);
      return n2(e3) ? e3 : 0;
    } } });
    for (var o2 = { INDEX_SIZE_ERR: 1, DOMSTRING_SIZE_ERR: 2, HIERARCHY_REQUEST_ERR: 3, WRONG_DOCUMENT_ERR: 4, INVALID_CHARACTER_ERR: 5, NO_DATA_ALLOWED_ERR: 6, NO_MODIFICATION_ALLOWED_ERR: 7, NOT_FOUND_ERR: 8, NOT_SUPPORTED_ERR: 9, INUSE_ATTRIBUTE_ERR: 10, INVALID_STATE_ERR: 11, SYNTAX_ERR: 12, INVALID_MODIFICATION_ERR: 13, NAMESPACE_ERR: 14, INVALID_ACCESS_ERR: 15, VALIDATION_ERR: 16, TYPE_MISMATCH_ERR: 17, SECURITY_ERR: 18, NETWORK_ERR: 19, ABORT_ERR: 20, URL_MISMATCH_ERR: 21, QUOTA_EXCEEDED_ERR: 22, TIMEOUT_ERR: 23, INVALID_NODE_TYPE_ERR: 24, DATA_CLONE_ERR: 25 }, i2 = Object.entries(o2), s2 = 0; s2 < i2.length; s2++) {
      a2[i2[s2][0]] = i2[s2][1];
    }
    function l2(e3, t3) {
      this.message = e3, this.locator = t3, Error.captureStackTrace && Error.captureStackTrace(this, l2);
    }
    return e2(l2), oe.DOMException = a2, oe.DOMExceptionName = t2, oe.ExceptionCode = o2, oe.ParseError = l2, oe;
  }
  var se, le, ce = {}, ue = {};
  function he() {
    if (se) return ue;
    function e2(e3) {
      try {
        "function" != typeof e3 && (e3 = RegExp);
        var t3 = new e3("\u{1D306}", "u").exec("\u{1D306}");
        return !!t3 && 2 === t3[0].length;
      } catch (e4) {
      }
      return false;
    }
    se = 1;
    var t2 = e2();
    function r2(e3) {
      if ("[" !== e3.source[0]) throw new Error(e3 + " can not be used with chars");
      return e3.source.slice(1, e3.source.lastIndexOf("]"));
    }
    function n2(e3, r3) {
      if ("[" !== e3.source[0]) throw new Error("/" + e3.source + "/ can not be used with chars_without");
      if (!r3 || "string" != typeof r3) throw new Error(JSON.stringify(r3) + " is not a valid search");
      if (-1 === e3.source.indexOf(r3)) throw new Error('"' + r3 + '" is not is /' + e3.source + "/");
      if ("-" === r3 && 1 !== e3.source.indexOf(r3)) throw new Error('"' + r3 + '" is not at the first postion of /' + e3.source + "/");
      return new RegExp(e3.source.replace(r3, ""), t2 ? "u" : "");
    }
    function a2(e3) {
      var r3 = this;
      return new RegExp(Array.prototype.slice.call(arguments).map(function(e4) {
        var t3 = "string" == typeof e4;
        if (t3 && void 0 === r3 && "|" === e4) throw new Error("use regg instead of reg to wrap expressions with `|`!");
        return t3 ? e4 : e4.source;
      }).join(""), t2 ? "mu" : "m");
    }
    function o2(e3) {
      if (0 === arguments.length) throw new Error("no parameters provided");
      return a2.apply(o2, ["(?:"].concat(Array.prototype.slice.call(arguments), [")"]));
    }
    var i2 = /[-\x09\x0A\x0D\x20-\x2C\x2E-\uD7FF\uE000-\uFFFD]/;
    t2 && (i2 = a2("[", r2(i2), "\\u{10000}-\\u{10FFFF}", "]"));
    var s2 = new RegExp("[^" + r2(i2) + "]", t2 ? "u" : ""), l2 = /[\x20\x09\x0D\x0A]/, c2 = r2(l2), u2 = a2(l2, "+"), h2 = a2(l2, "*"), d2 = /[:_a-zA-Z\xC0-\xD6\xD8-\xF6\xF8-\u02FF\u0370-\u1FFF\u200C-\u200D\u2070-\u218F\u2C00-\u2FEF\u3001-\uD7FF\uF900-\uFDCF\uFDF0-\uFFFD]/;
    t2 && (d2 = a2("[", r2(d2), "\\u{10000}-\\u{10FFFF}", "]"));
    var m2 = a2("[", r2(d2), r2(/[-.0-9\xB7]/), r2(/[\u0300-\u036F\u203F-\u2040]/), "]"), p2 = a2(d2, m2, "*"), f2 = a2(m2, "+"), x2 = a2("&", p2, ";"), g2 = o2(/&#[0-9]+;|&#x[0-9a-fA-F]+;/), w2 = o2(x2, "|", g2), E2 = a2("%", p2, ";"), b2 = o2(a2('"', o2(/[^%&"]/, "|", E2, "|", w2), "*", '"'), "|", a2("'", o2(/[^%&']/, "|", E2, "|", w2), "*", "'")), v2 = o2('"', o2(/[^<&"]/, "|", w2), "*", '"', "|", "'", o2(/[^<&']/, "|", w2), "*", "'"), A2 = a2(n2(d2, ":"), n2(m2, ":"), "*"), C2 = a2(A2, o2(":", A2), "?"), T2 = a2("^", C2, "$"), N2 = a2("(", C2, ")"), _2 = o2(/"[^"]*"|'[^']*'/), D2 = a2(/^<\?/, "(", p2, ")", o2(u2, "(", i2, "*?)"), "?", /\?>/), y2 = /[\x20\x0D\x0Aa-zA-Z0-9-'()+,./:=?;!*#@$_%]/, q2 = o2('"', y2, '*"', "|", "'", n2(y2, "'"), "*'"), S2 = "<!--", I2 = a2(S2, o2(n2(i2, "-"), "|", a2("-", n2(i2, "-"))), "*", "-->"), O2 = "#PCDATA", L2 = o2(a2(/\(/, h2, O2, o2(h2, /\|/, h2, C2), "*", h2, /\)\*/), "|", a2(/\(/, h2, O2, h2, /\)/)), R2 = o2("EMPTY", "|", "ANY", "|", L2, "|", a2(/\([^>]+\)/, /[?*+]?/)), M2 = a2("<!ELEMENT", u2, o2(C2, "|", E2), u2, o2(R2, "|", E2), h2, ">"), B2 = a2("NOTATION", u2, /\(/, h2, p2, o2(h2, /\|/, h2, p2), "*", h2, /\)/), F2 = a2(/\(/, h2, f2, o2(h2, /\|/, h2, f2), "*", h2, /\)/), k2 = o2(B2, "|", F2), U2 = o2(/CDATA|ID|IDREF|IDREFS|ENTITY|ENTITIES|NMTOKEN|NMTOKENS/, "|", k2), P2 = o2(/#REQUIRED|#IMPLIED/, "|", o2(o2("#FIXED", u2), "?", v2)), H2 = a2("<!ATTLIST", u2, p2, o2(u2, p2, u2, U2, u2, P2), "*", h2, ">"), V2 = "about:legacy-compat", $2 = o2('"' + V2 + '"', "|", "'" + V2 + "'"), G2 = "SYSTEM", Y2 = "PUBLIC", X2 = o2(o2(G2, u2, _2), "|", o2(Y2, u2, q2, u2, _2)), j2 = a2("^", o2(o2(G2, u2, "(?<SystemLiteralOnly>", _2, ")"), "|", o2(Y2, u2, "(?<PubidLiteral>", q2, ")", u2, "(?<SystemLiteral>", _2, ")"))), z2 = a2("^", q2, "$"), W2 = a2("^", _2, "$"), Q2 = o2(u2, "NDATA", u2, p2), Z2 = "<!ENTITY", J2 = a2(Z2, u2, p2, u2, o2(b2, "|", o2(X2, Q2, "?")), h2, ">"), K2 = o2(b2, "|", X2), ee2 = o2(J2, "|", a2(Z2, u2, "%", u2, p2, u2, K2, h2, ">")), te2 = a2(Y2, u2, q2), re2 = a2("<!NOTATION", u2, p2, u2, o2(X2, "|", te2), h2, ">"), ne2 = a2(h2, "=", h2), ae2 = /1[.]\d+/, oe2 = a2(u2, "version", ne2, o2("'", ae2, "'", "|", '"', ae2, '"')), ie2 = /[A-Za-z][-A-Za-z0-9._]*/, le2 = a2(/^<\?xml/, oe2, o2(u2, "encoding", ne2, o2('"', ie2, '"', "|", "'", ie2, "'")), "?", o2(u2, "standalone", ne2, o2("'", o2("yes", "|", "no"), "'", "|", '"', o2("yes", "|", "no"), '"')), "?", h2, /\?>/), ce2 = a2(i2, "*?", /\]\]>/), he2 = a2(/<!\[CDATA\[/, ce2);
    return ue.chars = r2, ue.chars_without = n2, ue.detectUnicodeSupport = e2, ue.reg = a2, ue.regg = o2, ue.ABOUT_LEGACY_COMPAT = V2, ue.ABOUT_LEGACY_COMPAT_SystemLiteral = $2, ue.AttlistDecl = H2, ue.CDATA_START = "<![CDATA[", ue.CDATA_END = "]]>", ue.CDSect = he2, ue.Char = i2, ue.Comment = I2, ue.COMMENT_START = S2, ue.COMMENT_END = "-->", ue.DOCTYPE_DECL_START = "<!DOCTYPE", ue.elementdecl = M2, ue.EntityDecl = ee2, ue.EntityValue = b2, ue.ExternalID = X2, ue.ExternalID_match = j2, ue.Name = p2, ue.NotationDecl = re2, ue.Reference = w2, ue.PEReference = E2, ue.PI = D2, ue.PUBLIC = Y2, ue.PubidLiteral = q2, ue.PubidLiteral_match = z2, ue.QName = C2, ue.QName_exact = T2, ue.QName_group = N2, ue.S = u2, ue.SChar_s = c2, ue.S_OPT = h2, ue.SYSTEM = G2, ue.SystemLiteral = _2, ue.SystemLiteral_match = W2, ue.InvalidChar = s2, ue.UNICODE_REPLACEMENT_CHARACTER = "\uFFFD", ue.UNICODE_SUPPORT = t2, ue.XMLDecl = le2, ue;
  }
  function de() {
    if (le) return ce;
    le = 1;
    var e2 = ne(), t2 = e2.find, r2 = e2.hasDefaultHTMLNamespace, n2 = e2.hasOwn, a2 = e2.isHTMLMimeType, o2 = e2.isHTMLRawTextElement, i2 = e2.isHTMLVoidElement, s2 = e2.MIME_TYPE, l2 = e2.NAMESPACE, c2 = /* @__PURE__ */ Symbol(), u2 = ie(), h2 = u2.DOMException, d2 = u2.DOMExceptionName, m2 = he();
    function p2(e3) {
      if (e3 !== c2) throw new TypeError("Illegal constructor");
    }
    function f2(e3) {
      return "" !== e3;
    }
    function x2(e3, t3) {
      return n2(e3, t3) || (e3[t3] = true), e3;
    }
    function g2(e3) {
      if (!e3) return [];
      var t3 = (function(e4) {
        return e4 ? e4.split(/[\t\n\f\r ]+/).filter(f2) : [];
      })(e3);
      return Object.keys(t3.reduce(x2, {}));
    }
    function w2(e3) {
      if (!m2.QName_exact.test(e3)) throw new h2(h2.INVALID_CHARACTER_ERR, 'invalid character in qualified name "' + e3 + '"');
    }
    function E2(t3, r3) {
      w2(r3), t3 = t3 || null;
      var n3 = null, a3 = r3;
      if (r3.indexOf(":") >= 0) {
        var o3 = r3.split(":");
        n3 = o3[0], a3 = o3[1];
      }
      if (null !== n3 && null === t3) throw new h2(h2.NAMESPACE_ERR, "prefix is non-null and namespace is null");
      if ("xml" === n3 && t3 !== e2.NAMESPACE.XML) throw new h2(h2.NAMESPACE_ERR, 'prefix is "xml" and namespace is not the XML namespace');
      if (("xmlns" === n3 || "xmlns" === r3) && t3 !== e2.NAMESPACE.XMLNS) throw new h2(h2.NAMESPACE_ERR, 'either qualifiedName or prefix is "xmlns" and namespace is not the XMLNS namespace');
      if (t3 === e2.NAMESPACE.XMLNS && "xmlns" !== n3 && "xmlns" !== r3) throw new h2(h2.NAMESPACE_ERR, 'namespace is the XMLNS namespace and neither qualifiedName nor prefix is "xmlns"');
      return [t3, n3, a3];
    }
    function b2(e3, t3) {
      for (var r3 in e3) n2(e3, r3) && (t3[r3] = e3[r3]);
    }
    function v2(e3, t3) {
      var r3 = e3.prototype;
      if (!(r3 instanceof t3)) {
        let n3 = function() {
        };
        n3.prototype = t3.prototype, b2(r3, n3 = new n3()), e3.prototype = r3 = n3;
      }
      r3.constructor != e3 && ("function" != typeof e3 && console.error("unknown Class:" + e3), r3.constructor = e3);
    }
    var A2 = {}, C2 = A2.ELEMENT_NODE = 1, T2 = A2.ATTRIBUTE_NODE = 2, N2 = A2.TEXT_NODE = 3, _2 = A2.CDATA_SECTION_NODE = 4, D2 = A2.ENTITY_REFERENCE_NODE = 5, y2 = A2.ENTITY_NODE = 6, q2 = A2.PROCESSING_INSTRUCTION_NODE = 7, S2 = A2.COMMENT_NODE = 8, I2 = A2.DOCUMENT_NODE = 9, O2 = A2.DOCUMENT_TYPE_NODE = 10, L2 = A2.DOCUMENT_FRAGMENT_NODE = 11, R2 = A2.NOTATION_NODE = 12, M2 = e2.freeze({ DOCUMENT_POSITION_DISCONNECTED: 1, DOCUMENT_POSITION_PRECEDING: 2, DOCUMENT_POSITION_FOLLOWING: 4, DOCUMENT_POSITION_CONTAINS: 8, DOCUMENT_POSITION_CONTAINED_BY: 16, DOCUMENT_POSITION_IMPLEMENTATION_SPECIFIC: 32 });
    function B2(e3, t3) {
      if (t3.length < e3.length) return B2(t3, e3);
      var r3 = null;
      for (var n3 in e3) {
        if (e3[n3] !== t3[n3]) return r3;
        r3 = e3[n3];
      }
      return r3;
    }
    function F2(e3) {
      return e3.guid || (e3.guid = Math.random()), e3.guid;
    }
    function k2() {
    }
    function U2(e3, t3) {
      this._node = e3, this._refresh = t3, P2(this);
    }
    function P2(e3) {
      var t3 = e3._node._inc || e3._node.ownerDocument._inc;
      if (e3._inc !== t3) {
        var r3 = e3._refresh(e3._node);
        if (Oe(e3, "length", r3.length), !e3.$$length || r3.length < e3.$$length) for (var a3 = r3.length; a3 in e3; a3++) n2(e3, a3) && delete e3[a3];
        b2(r3, e3), e3._inc = t3;
      }
    }
    function H2() {
    }
    function V2(e3, t3) {
      for (var r3 = 0; r3 < e3.length; ) {
        if (e3[r3] === t3) return r3;
        r3++;
      }
    }
    function $2(e3, t3, r3, n3) {
      if (n3 ? t3[V2(t3, n3)] = r3 : (t3[t3.length] = r3, t3.length++), e3) {
        r3.ownerElement = e3;
        var a3 = e3.ownerDocument;
        a3 && (n3 && Z2(a3, e3, n3), (function(e4, t4, r4) {
          e4 && e4._inc++;
          var n4 = r4.namespaceURI;
          n4 === l2.XMLNS && (t4._nsMap[r4.prefix ? r4.localName : ""] = r4.value);
        })(a3, e3, r3));
      }
    }
    function G2(e3, t3, r3) {
      var n3 = V2(t3, r3);
      if (n3 >= 0) {
        for (var a3 = t3.length - 1; n3 <= a3; ) t3[n3] = t3[++n3];
        if (t3.length = a3, e3) {
          var o3 = e3.ownerDocument;
          o3 && Z2(o3, e3, r3), r3.ownerElement = null;
        }
      }
    }
    function Y2() {
    }
    function X2(e3) {
      p2(e3);
    }
    function j2(e3) {
      return ("<" == e3 ? "&lt;" : ">" == e3 && "&gt;") || "&" == e3 && "&amp;" || '"' == e3 && "&quot;" || "&#" + e3.charCodeAt() + ";";
    }
    function z2(e3, t3) {
      W2(e3, null, { enter: function(e4) {
        return !t3(e4) || W2.STOP;
      } });
    }
    function W2(e3, t3, r3) {
      for (var n3 = [{ node: e3, context: t3, phase: W2.ENTER }]; n3.length > 0; ) {
        var a3 = n3.pop();
        if (a3.phase === W2.ENTER) {
          var o3 = r3.enter(a3.node, a3.context);
          if (o3 === W2.STOP) return W2.STOP;
          if (n3.push({ node: a3.node, context: o3, phase: W2.EXIT }), null == o3) continue;
          for (var i3 = a3.node.lastChild; i3; ) n3.push({ node: i3, context: o3, phase: W2.ENTER }), i3 = i3.previousSibling;
        } else r3.exit && r3.exit(a3.node, a3.context);
      }
    }
    function Q2(e3, t3) {
      p2(e3);
      var r3 = t3 || {};
      this.ownerDocument = this, this.contentType = r3.contentType || s2.XML_APPLICATION, this.type = a2(this.contentType) ? "html" : "xml";
    }
    function Z2(e3, t3, r3, n3) {
      e3 && e3._inc++, r3.namespaceURI === l2.XMLNS && delete t3._nsMap[r3.prefix ? r3.localName : ""];
    }
    function J2(e3, t3, r3) {
      if (e3 && e3._inc) {
        e3._inc++;
        var n3 = t3.childNodes;
        if (r3 && !r3.nextSibling) n3[n3.length++] = r3;
        else {
          for (var a3 = t3.firstChild, o3 = 0; a3; ) n3[o3++] = a3, a3 = a3.nextSibling;
          n3.length = o3, delete n3[n3.length];
        }
      }
    }
    function K2(e3, t3) {
      if (e3 !== t3.parentNode) throw new h2(h2.NOT_FOUND_ERR, "child's parent is not parent");
      var r3 = t3.previousSibling, n3 = t3.nextSibling;
      return r3 ? r3.nextSibling = n3 : e3.firstChild = n3, n3 ? n3.previousSibling = r3 : e3.lastChild = r3, J2(e3.ownerDocument, e3), t3.parentNode = null, t3.previousSibling = null, t3.nextSibling = null, t3;
    }
    function ee2(e3) {
      return e3 && e3.nodeType === X2.DOCUMENT_TYPE_NODE;
    }
    function te2(e3) {
      return e3 && e3.nodeType === X2.ELEMENT_NODE;
    }
    function re2(e3) {
      return e3 && e3.nodeType === X2.TEXT_NODE;
    }
    function ae2(e3, r3) {
      var n3 = e3.childNodes || [];
      if (t2(n3, te2) || ee2(r3)) return false;
      var a3 = t2(n3, ee2);
      return !(r3 && a3 && n3.indexOf(a3) > n3.indexOf(r3));
    }
    function oe2(e3, r3) {
      var n3 = e3.childNodes || [];
      if (t2(n3, function(e4) {
        return te2(e4) && e4 !== r3;
      })) return false;
      var a3 = t2(n3, ee2);
      return !(r3 && a3 && n3.indexOf(a3) > n3.indexOf(r3));
    }
    function se2(e3, t3, r3) {
      if (!(function(e4) {
        return e4 && (e4.nodeType === X2.DOCUMENT_NODE || e4.nodeType === X2.DOCUMENT_FRAGMENT_NODE || e4.nodeType === X2.ELEMENT_NODE);
      })(e3)) throw new h2(h2.HIERARCHY_REQUEST_ERR, "Unexpected parent node type " + e3.nodeType);
      if (r3 && r3.parentNode !== e3) throw new h2(h2.NOT_FOUND_ERR, "child not in parent");
      if (!(function(e4) {
        return e4 && (e4.nodeType === X2.CDATA_SECTION_NODE || e4.nodeType === X2.COMMENT_NODE || e4.nodeType === X2.DOCUMENT_FRAGMENT_NODE || e4.nodeType === X2.DOCUMENT_TYPE_NODE || e4.nodeType === X2.ELEMENT_NODE || e4.nodeType === X2.PROCESSING_INSTRUCTION_NODE || e4.nodeType === X2.TEXT_NODE);
      })(t3) || ee2(t3) && e3.nodeType !== X2.DOCUMENT_NODE) throw new h2(h2.HIERARCHY_REQUEST_ERR, "Unexpected node type " + t3.nodeType + " for parent node type " + e3.nodeType);
    }
    function ue2(e3, r3, n3) {
      var a3 = e3.childNodes || [], o3 = r3.childNodes || [];
      if (r3.nodeType === X2.DOCUMENT_FRAGMENT_NODE) {
        var i3 = o3.filter(te2);
        if (i3.length > 1 || t2(o3, re2)) throw new h2(h2.HIERARCHY_REQUEST_ERR, "More than one element or text in fragment");
        if (1 === i3.length && !ae2(e3, n3)) throw new h2(h2.HIERARCHY_REQUEST_ERR, "Element in fragment can not be inserted before doctype");
      }
      if (te2(r3) && !ae2(e3, n3)) throw new h2(h2.HIERARCHY_REQUEST_ERR, "Only one element can be added and only after doctype");
      if (ee2(r3)) {
        if (t2(a3, ee2)) throw new h2(h2.HIERARCHY_REQUEST_ERR, "Only one doctype is allowed");
        var s3 = t2(a3, te2);
        if (n3 && a3.indexOf(s3) < a3.indexOf(n3)) throw new h2(h2.HIERARCHY_REQUEST_ERR, "Doctype can only be inserted before an element");
        if (!n3 && s3) throw new h2(h2.HIERARCHY_REQUEST_ERR, "Doctype can not be appended since element is present");
      }
    }
    function de2(e3, r3, n3) {
      var a3 = e3.childNodes || [], o3 = r3.childNodes || [];
      if (r3.nodeType === X2.DOCUMENT_FRAGMENT_NODE) {
        var i3 = o3.filter(te2);
        if (i3.length > 1 || t2(o3, re2)) throw new h2(h2.HIERARCHY_REQUEST_ERR, "More than one element or text in fragment");
        if (1 === i3.length && !oe2(e3, n3)) throw new h2(h2.HIERARCHY_REQUEST_ERR, "Element in fragment can not be inserted before doctype");
      }
      if (te2(r3) && !oe2(e3, n3)) throw new h2(h2.HIERARCHY_REQUEST_ERR, "Only one element can be added and only after doctype");
      if (ee2(r3)) {
        let l3 = function(e4) {
          return ee2(e4) && e4 !== n3;
        };
        if (t2(a3, l3)) throw new h2(h2.HIERARCHY_REQUEST_ERR, "Only one doctype is allowed");
        var s3 = t2(a3, te2);
        if (n3 && a3.indexOf(s3) < a3.indexOf(n3)) throw new h2(h2.HIERARCHY_REQUEST_ERR, "Doctype can only be inserted before an element");
      }
    }
    function me2(e3, t3, r3, n3) {
      se2(e3, t3, r3), e3.nodeType === X2.DOCUMENT_NODE && (n3 || ue2)(e3, t3, r3);
      var a3 = t3.parentNode;
      if (a3 && a3.removeChild(t3), t3.nodeType === L2) {
        var o3 = t3.firstChild;
        if (null == o3) return t3;
        var i3 = t3.lastChild;
      } else o3 = i3 = t3;
      var s3 = r3 ? r3.previousSibling : e3.lastChild;
      o3.previousSibling = s3, i3.nextSibling = r3, s3 ? s3.nextSibling = o3 : e3.firstChild = o3, null == r3 ? e3.lastChild = i3 : r3.previousSibling = i3;
      do {
        o3.parentNode = e3;
      } while (o3 !== i3 && (o3 = o3.nextSibling));
      return J2(e3.ownerDocument || e3, e3, t3), t3.nodeType == L2 && (t3.firstChild = t3.lastChild = null), t3;
    }
    function pe2(e3) {
      p2(e3), this._nsMap = /* @__PURE__ */ Object.create(null);
    }
    function fe2(e3) {
      p2(e3), this.namespaceURI = null, this.prefix = null, this.ownerElement = null;
    }
    function xe2(e3) {
      p2(e3);
    }
    function ge2(e3) {
      p2(e3);
    }
    function we2(e3) {
      p2(e3);
    }
    function Ee2(e3) {
      p2(e3);
    }
    function be2(e3) {
      p2(e3);
    }
    function ve2(e3) {
      p2(e3);
    }
    function Ae2(e3) {
      p2(e3);
    }
    function Ce2(e3) {
      p2(e3);
    }
    function Te2(e3) {
      p2(e3);
    }
    function Ne2(e3) {
      p2(e3);
    }
    function _e2() {
    }
    function De(e3) {
      var t3;
      t3 = "function" == typeof e3 ? { requireWellFormed: false, splitCDATASections: true, nodeFilter: e3 } : null != e3 ? { requireWellFormed: !!e3.requireWellFormed, splitCDATASections: false !== e3.splitCDATASections, nodeFilter: e3.nodeFilter || null } : { requireWellFormed: false, splitCDATASections: true, nodeFilter: null };
      var r3 = [], n3 = this.nodeType === I2 && this.documentElement || this, a3 = n3.prefix, o3 = n3.namespaceURI;
      if (o3 && null == a3 && null == (a3 = n3.lookupPrefix(o3))) var i3 = [{ namespace: o3, prefix: null }];
      return Se(this, r3, i3, t3), r3.join("");
    }
    function ye(e3, t3, r3) {
      var n3 = e3.prefix || "", a3 = e3.namespaceURI;
      if (!a3) return false;
      if ("xml" === n3 && a3 === l2.XML || a3 === l2.XMLNS) return false;
      for (var o3 = r3.length; o3--; ) {
        var i3 = r3[o3];
        if (i3.prefix === n3) return i3.namespace !== a3;
      }
      return true;
    }
    function qe(e3, t3, r3) {
      e3.push(" ", t3, '="', r3.replace(/[<>&"\t\n\r]/g, j2), '"');
    }
    function Se(e3, t3, r3, n3) {
      r3 || (r3 = []);
      var a3 = n3.nodeFilter, s3 = n3.requireWellFormed, c3 = n3.splitCDATASections, u3 = "html" === (e3.nodeType === I2 ? e3 : e3.ownerDocument).type;
      W2(e3, { ns: r3 }, { enter: function(e4, r4) {
        var p3 = r4.ns;
        if (a3) {
          if (!(e4 = a3(e4))) return null;
          if ("string" == typeof e4) return t3.push(e4), null;
        }
        switch (e4.nodeType) {
          case C2:
            var f3 = e4.attributes, x3 = f3.length, g3 = e4.tagName, w3 = g3;
            if (!u3 && !e4.prefix && e4.namespaceURI) {
              for (var E3, b3 = 0; b3 < f3.length; b3++) if ("xmlns" === f3.item(b3).name) {
                E3 = f3.item(b3).value;
                break;
              }
              if (!E3) for (var v3 = p3.length - 1; v3 >= 0; v3--) {
                if ("" === (A3 = p3[v3]).prefix && A3.namespace === e4.namespaceURI) {
                  E3 = A3.namespace;
                  break;
                }
              }
              if (E3 !== e4.namespaceURI) for (v3 = p3.length - 1; v3 >= 0; v3--) {
                var A3;
                if ((A3 = p3[v3]).namespace === e4.namespaceURI) {
                  A3.prefix && (w3 = A3.prefix + ":" + g3);
                  break;
                }
              }
            }
            t3.push("<", w3);
            for (var y3 = p3.slice(), R3 = 0; R3 < x3; R3++) {
              "xmlns" == (M3 = f3.item(R3)).prefix ? y3.push({ prefix: M3.localName, namespace: M3.value }) : "xmlns" == M3.nodeName && y3.push({ prefix: "", namespace: M3.value });
            }
            for (R3 = 0; R3 < x3; R3++) {
              var M3;
              if (ye(M3 = f3.item(R3), 0, y3)) {
                var B3 = M3.prefix || "", F3 = M3.namespaceURI;
                qe(t3, B3 ? "xmlns:" + B3 : "xmlns", F3), y3.push({ prefix: B3, namespace: F3 });
              }
              var k3 = a3 ? a3(M3) : M3;
              k3 && ("string" == typeof k3 ? t3.push(k3) : qe(t3, k3.name, k3.value));
            }
            if (g3 === w3 && ye(e4, 0, y3)) {
              var U3 = e4.prefix || "";
              F3 = e4.namespaceURI;
              qe(t3, U3 ? "xmlns:" + U3 : "xmlns", F3), y3.push({ prefix: U3, namespace: F3 });
            }
            var P3 = !e4.firstChild;
            if (P3 && (u3 || e4.namespaceURI === l2.HTML) && (P3 = i2(g3)), P3) return t3.push("/>"), null;
            if (t3.push(">"), u3 && o2(g3)) {
              for (var H3 = e4.firstChild; H3; ) H3.data ? t3.push(H3.data) : Se(H3, t3, y3.slice(), n3), H3 = H3.nextSibling;
              return t3.push("</", w3, ">"), null;
            }
            return { ns: y3, tag: w3 };
          case I2:
          case L2:
            if (s3 && e4.nodeType === I2 && null == e4.documentElement) throw new h2("The Document has no documentElement", d2.InvalidStateError);
            return { ns: p3 };
          case T2:
            return qe(t3, e4.name, e4.value), null;
          case N2:
            if (s3 && m2.InvalidChar.test(e4.data)) throw new h2("The Text node data contains characters outside the XML Char production", d2.InvalidStateError);
            return t3.push(e4.data.replace(/[<&>]/g, j2)), null;
          case _2:
            if (s3 && -1 !== e4.data.indexOf("]]>")) throw new h2('The CDATASection data contains "]]>"', d2.InvalidStateError);
            return c3 ? t3.push(m2.CDATA_START, e4.data.replace(/]]>/g, "]]]]><![CDATA[>"), m2.CDATA_END) : t3.push(m2.CDATA_START, e4.data, m2.CDATA_END), null;
          case S2:
            if (s3) {
              if (m2.InvalidChar.test(e4.data)) throw new h2("The comment node data contains characters outside the XML Char production", d2.InvalidStateError);
              if (-1 !== e4.data.indexOf("--") || "-" === e4.data[e4.data.length - 1]) throw new h2('The comment node data contains "--" or ends with "-"', d2.InvalidStateError);
            }
            return t3.push(m2.COMMENT_START, e4.data, m2.COMMENT_END), null;
          case O2:
            var V3 = e4.publicId, $3 = e4.systemId;
            if (s3) {
              if (V3 && !m2.PubidLiteral_match.test(V3)) throw new h2("DocumentType publicId is not a valid PubidLiteral", d2.InvalidStateError);
              if ($3 && "." !== $3 && !m2.SystemLiteral_match.test($3)) throw new h2("DocumentType systemId is not a valid SystemLiteral", d2.InvalidStateError);
              if (e4.internalSubset && -1 !== e4.internalSubset.indexOf("]>")) throw new h2('DocumentType internalSubset contains "]>"', d2.InvalidStateError);
            }
            return t3.push(m2.DOCTYPE_DECL_START, " ", e4.name), V3 ? (t3.push(" ", m2.PUBLIC, " ", V3), $3 && "." !== $3 && t3.push(" ", $3)) : $3 && "." !== $3 && t3.push(" ", m2.SYSTEM, " ", $3), e4.internalSubset && t3.push(" [", e4.internalSubset, "]"), t3.push(">"), null;
          case q2:
            if (s3) {
              if (-1 !== e4.target.indexOf(":") || "xml" === e4.target.toLowerCase()) throw new h2("The ProcessingInstruction target is not well-formed", d2.InvalidStateError);
              if (m2.InvalidChar.test(e4.data)) throw new h2("The ProcessingInstruction data contains characters outside the XML Char production", d2.InvalidStateError);
              if (-1 !== e4.data.indexOf("?>")) throw new h2('The ProcessingInstruction data contains "?>"', d2.InvalidStateError);
            }
            return t3.push("<?", e4.target, " ", e4.data, "?>"), null;
          case D2:
            return t3.push("&", e4.nodeName, ";"), null;
          default:
            return t3.push("??", e4.nodeName), null;
        }
      }, exit: function(e4, r4) {
        r4 && r4.tag && t3.push("</", r4.tag, ">");
      } });
    }
    function Ie(e3, t3, r3) {
      var a3;
      return W2(t3, null, { enter: function(t4, o3) {
        var i3 = new t4.constructor(c2);
        for (var s3 in t4) if (n2(t4, s3)) {
          var l3 = t4[s3];
          "object" != typeof l3 && l3 != i3[s3] && (i3[s3] = l3);
        }
        t4.childNodes && (i3.childNodes = new k2()), i3.ownerDocument = e3;
        var u3 = r3;
        switch (i3.nodeType) {
          case C2:
            var h3 = t4.attributes, d3 = i3.attributes = new H2(), m3 = h3.length;
            d3._ownerElement = i3;
            for (var p3 = 0; p3 < m3; p3++) i3.setAttributeNode(Ie(e3, h3.item(p3), true));
            break;
          case T2:
            u3 = true;
        }
        return null !== o3 ? o3.appendChild(i3) : a3 = i3, u3 ? i3 : null;
      } }), a3;
    }
    function Oe(e3, t3, r3) {
      e3[t3] = r3;
    }
    function Le(e3) {
      for (var t3 = [], r3 = e3.firstChild; r3; ) r3.nodeType === C2 && t3.push(r3), r3 = r3.nextSibling;
      return t3;
    }
    k2.prototype = { length: 0, item: function(e3) {
      return e3 >= 0 && e3 < this.length ? this[e3] : null;
    }, toString: function(e3) {
      var t3;
      t3 = "function" == typeof e3 ? { requireWellFormed: false, splitCDATASections: true, nodeFilter: e3 } : e3 ? { requireWellFormed: !!e3.requireWellFormed, splitCDATASections: false !== e3.splitCDATASections, nodeFilter: e3.nodeFilter || null } : { requireWellFormed: false, splitCDATASections: true, nodeFilter: null };
      for (var r3 = [], n3 = 0; n3 < this.length; n3++) Se(this[n3], r3, null, t3);
      return r3.join("");
    }, filter: function(e3) {
      return Array.prototype.filter.call(this, e3);
    }, indexOf: function(e3) {
      return Array.prototype.indexOf.call(this, e3);
    } }, k2.prototype[Symbol.iterator] = function() {
      var e3 = this, t3 = 0;
      return { next: function() {
        return t3 < e3.length ? { value: e3[t3++], done: false } : { done: true };
      }, return: function() {
        return { done: true };
      } };
    }, U2.prototype.item = function(e3) {
      return P2(this), this[e3] || null;
    }, v2(U2, k2), H2.prototype = { length: 0, item: k2.prototype.item, getNamedItem: function(e3) {
      this._ownerElement && this._ownerElement._isInHTMLDocumentAndNamespace() && (e3 = e3.toLowerCase());
      for (var t3 = 0; t3 < this.length; ) {
        var r3 = this[t3];
        if (r3.nodeName === e3) return r3;
        t3++;
      }
      return null;
    }, setNamedItem: function(e3) {
      var t3 = e3.ownerElement;
      if (t3 && t3 !== this._ownerElement) throw new h2(h2.INUSE_ATTRIBUTE_ERR);
      var r3 = this.getNamedItemNS(e3.namespaceURI, e3.localName);
      return r3 === e3 ? e3 : ($2(this._ownerElement, this, e3, r3), r3);
    }, setNamedItemNS: function(e3) {
      return this.setNamedItem(e3);
    }, removeNamedItem: function(e3) {
      var t3 = this.getNamedItem(e3);
      if (!t3) throw new h2(h2.NOT_FOUND_ERR, e3);
      return G2(this._ownerElement, this, t3), t3;
    }, removeNamedItemNS: function(e3, t3) {
      var r3 = this.getNamedItemNS(e3, t3);
      if (!r3) throw new h2(h2.NOT_FOUND_ERR, e3 ? e3 + " : " + t3 : t3);
      return G2(this._ownerElement, this, r3), r3;
    }, getNamedItemNS: function(e3, t3) {
      e3 || (e3 = null);
      for (var r3 = 0; r3 < this.length; ) {
        var n3 = this[r3];
        if (n3.localName === t3 && n3.namespaceURI === e3) return n3;
        r3++;
      }
      return null;
    } }, H2.prototype[Symbol.iterator] = function() {
      var e3 = this, t3 = 0;
      return { next: function() {
        return t3 < e3.length ? { value: e3[t3++], done: false } : { done: true };
      }, return: function() {
        return { done: true };
      } };
    }, Y2.prototype = { hasFeature: function(e3, t3) {
      return true;
    }, createDocument: function(e3, t3, r3) {
      var n3 = s2.XML_APPLICATION;
      e3 === l2.HTML ? n3 = s2.XML_XHTML_APPLICATION : e3 === l2.SVG && (n3 = s2.XML_SVG_IMAGE);
      var a3 = new Q2(c2, { contentType: n3 });
      if (a3.implementation = this, a3.childNodes = new k2(), a3.doctype = r3 || null, r3 && a3.appendChild(r3), t3) {
        var o3 = a3.createElementNS(e3, t3);
        a3.appendChild(o3);
      }
      return a3;
    }, createDocumentType: function(e3, t3, r3, n3) {
      w2(e3);
      var a3 = new be2(c2);
      return a3.name = e3, a3.nodeName = e3, a3.publicId = t3 || "", a3.systemId = r3 || "", a3.internalSubset = n3 || "", a3.childNodes = new k2(), a3;
    }, createHTMLDocument: function(e3) {
      var t3 = new Q2(c2, { contentType: s2.HTML });
      if (t3.implementation = this, t3.childNodes = new k2(), false !== e3) {
        t3.doctype = this.createDocumentType("html"), t3.doctype.ownerDocument = t3, t3.appendChild(t3.doctype);
        var r3 = t3.createElement("html");
        t3.appendChild(r3);
        var n3 = t3.createElement("head");
        if (r3.appendChild(n3), "string" == typeof e3) {
          var a3 = t3.createElement("title");
          a3.appendChild(t3.createTextNode(e3)), n3.appendChild(a3);
        }
        r3.appendChild(t3.createElement("body"));
      }
      return t3;
    } }, X2.prototype = { firstChild: null, lastChild: null, previousSibling: null, nextSibling: null, parentNode: null, get parentElement() {
      return this.parentNode && this.parentNode.nodeType === this.ELEMENT_NODE ? this.parentNode : null;
    }, childNodes: null, ownerDocument: null, nodeValue: null, namespaceURI: null, prefix: null, localName: null, baseURI: "about:blank", get isConnected() {
      var e3 = this.getRootNode();
      return e3 && e3.nodeType === e3.DOCUMENT_NODE;
    }, contains: function(e3) {
      if (!e3) return false;
      var t3 = e3;
      do {
        if (this === t3) return true;
        t3 = t3.parentNode;
      } while (t3);
      return false;
    }, getRootNode: function(e3) {
      var t3 = this;
      do {
        if (!t3.parentNode) return t3;
        t3 = t3.parentNode;
      } while (t3);
    }, isEqualNode: function(e3) {
      if (!e3) return false;
      for (var t3 = [{ node: this, other: e3 }]; t3.length > 0; ) {
        var r3 = t3.pop(), n3 = r3.node, a3 = r3.other;
        if (n3.nodeType !== a3.nodeType) return false;
        switch (n3.nodeType) {
          case n3.DOCUMENT_TYPE_NODE:
            if (n3.name !== a3.name) return false;
            if (n3.publicId !== a3.publicId) return false;
            if (n3.systemId !== a3.systemId) return false;
            break;
          case n3.ELEMENT_NODE:
            if (n3.namespaceURI !== a3.namespaceURI) return false;
            if (n3.prefix !== a3.prefix) return false;
            if (n3.localName !== a3.localName) return false;
            if (n3.attributes.length !== a3.attributes.length) return false;
            for (var o3 = 0; o3 < n3.attributes.length; o3++) {
              var i3 = n3.attributes.item(o3), s3 = a3.getAttributeNodeNS(i3.namespaceURI, i3.localName);
              if (!s3) return false;
              t3.push({ node: i3, other: s3 });
            }
            break;
          case n3.ATTRIBUTE_NODE:
            if (n3.namespaceURI !== a3.namespaceURI) return false;
            if (n3.localName !== a3.localName) return false;
            if (n3.value !== a3.value) return false;
            break;
          case n3.PROCESSING_INSTRUCTION_NODE:
            if (n3.target !== a3.target || n3.data !== a3.data) return false;
            break;
          case n3.TEXT_NODE:
          case n3.CDATA_SECTION_NODE:
          case n3.COMMENT_NODE:
            if (n3.data !== a3.data) return false;
        }
        if (n3.childNodes.length !== a3.childNodes.length) return false;
        for (o3 = n3.childNodes.length - 1; o3 >= 0; o3--) t3.push({ node: n3.childNodes[o3], other: a3.childNodes[o3] });
      }
      return true;
    }, isSameNode: function(e3) {
      return this === e3;
    }, insertBefore: function(e3, t3) {
      return me2(this, e3, t3);
    }, replaceChild: function(e3, t3) {
      me2(this, e3, t3, de2), t3 && this.removeChild(t3);
    }, removeChild: function(e3) {
      return K2(this, e3);
    }, appendChild: function(e3) {
      return this.insertBefore(e3, null);
    }, hasChildNodes: function() {
      return null != this.firstChild;
    }, cloneNode: function(e3) {
      return Ie(this.ownerDocument || this, this, e3);
    }, normalize: function() {
      W2(this, null, { enter: function(e3) {
        for (var t3 = e3.firstChild; t3; ) {
          var r3 = t3.nextSibling;
          null !== r3 && r3.nodeType === N2 && t3.nodeType === N2 ? (e3.removeChild(r3), t3.appendData(r3.data)) : t3 = r3;
        }
        return true;
      } });
    }, isSupported: function(e3, t3) {
      return this.ownerDocument.implementation.hasFeature(e3, t3);
    }, lookupPrefix: function(e3) {
      for (var t3 = this; t3; ) {
        var r3 = t3._nsMap;
        if (r3) {
          for (var a3 in r3) if (n2(r3, a3) && r3[a3] === e3) return a3;
        }
        t3 = t3.nodeType == T2 ? t3.ownerDocument : t3.parentNode;
      }
      return null;
    }, lookupNamespaceURI: function(e3) {
      for (var t3 = this; t3; ) {
        var r3 = t3._nsMap;
        if (r3 && n2(r3, e3)) return r3[e3];
        t3 = t3.nodeType == T2 ? t3.ownerDocument : t3.parentNode;
      }
      return null;
    }, isDefaultNamespace: function(e3) {
      return null == this.lookupPrefix(e3);
    }, compareDocumentPosition: function(e3) {
      if (this === e3) return 0;
      var t3 = e3, r3 = this, n3 = null, a3 = null;
      if (t3 instanceof fe2 && (t3 = (n3 = t3).ownerElement), r3 instanceof fe2 && (r3 = (a3 = r3).ownerElement, n3 && t3 && r3 === t3)) for (var o3, i3 = 0; o3 = r3.attributes[i3]; i3++) {
        if (o3 === n3) return M2.DOCUMENT_POSITION_IMPLEMENTATION_SPECIFIC + M2.DOCUMENT_POSITION_PRECEDING;
        if (o3 === a3) return M2.DOCUMENT_POSITION_IMPLEMENTATION_SPECIFIC + M2.DOCUMENT_POSITION_FOLLOWING;
      }
      if (!t3 || !r3 || r3.ownerDocument !== t3.ownerDocument) return M2.DOCUMENT_POSITION_DISCONNECTED + M2.DOCUMENT_POSITION_IMPLEMENTATION_SPECIFIC + (F2(r3.ownerDocument) > F2(t3.ownerDocument) ? M2.DOCUMENT_POSITION_FOLLOWING : M2.DOCUMENT_POSITION_PRECEDING);
      if (a3 && t3 === r3) return M2.DOCUMENT_POSITION_CONTAINS + M2.DOCUMENT_POSITION_PRECEDING;
      if (n3 && t3 === r3) return M2.DOCUMENT_POSITION_CONTAINED_BY + M2.DOCUMENT_POSITION_FOLLOWING;
      for (var s3 = [], l3 = t3.parentNode; l3; ) {
        if (!a3 && l3 === r3) return M2.DOCUMENT_POSITION_CONTAINED_BY + M2.DOCUMENT_POSITION_FOLLOWING;
        s3.push(l3), l3 = l3.parentNode;
      }
      s3.reverse();
      for (var c3 = [], u3 = r3.parentNode; u3; ) {
        if (!n3 && u3 === t3) return M2.DOCUMENT_POSITION_CONTAINS + M2.DOCUMENT_POSITION_PRECEDING;
        c3.push(u3), u3 = u3.parentNode;
      }
      c3.reverse();
      var h3 = B2(s3, c3);
      for (var d3 in h3.childNodes) {
        var m3 = h3.childNodes[d3];
        if (m3 === r3) return M2.DOCUMENT_POSITION_FOLLOWING;
        if (m3 === t3) return M2.DOCUMENT_POSITION_PRECEDING;
        if (c3.indexOf(m3) >= 0) return M2.DOCUMENT_POSITION_FOLLOWING;
        if (s3.indexOf(m3) >= 0) return M2.DOCUMENT_POSITION_PRECEDING;
      }
      return 0;
    } }, b2(A2, X2), b2(A2, X2.prototype), b2(M2, X2), b2(M2, X2.prototype), W2.STOP = /* @__PURE__ */ Symbol("walkDOM.STOP"), W2.ENTER = 0, W2.EXIT = 1, Q2.prototype = { implementation: null, nodeName: "#document", nodeType: I2, doctype: null, documentElement: null, _inc: 1, insertBefore: function(e3, t3) {
      if (e3.nodeType === L2) {
        for (var r3 = e3.firstChild; r3; ) {
          var n3 = r3.nextSibling;
          this.insertBefore(r3, t3), r3 = n3;
        }
        return e3;
      }
      return me2(this, e3, t3), e3.ownerDocument = this, null === this.documentElement && e3.nodeType === C2 && (this.documentElement = e3), e3;
    }, removeChild: function(e3) {
      var t3 = K2(this, e3);
      return t3 === this.documentElement && (this.documentElement = null), t3;
    }, replaceChild: function(e3, t3) {
      me2(this, e3, t3, de2), e3.ownerDocument = this, t3 && this.removeChild(t3), te2(e3) && (this.documentElement = e3);
    }, importNode: function(e3, t3) {
      return (function(e4, t4, r3) {
        var n3;
        return W2(t4, null, { enter: function(t5, a3) {
          var o3 = t5.cloneNode(false);
          return o3.ownerDocument = e4, o3.parentNode = null, null === a3 ? n3 = o3 : a3.appendChild(o3), t5.nodeType === T2 || r3 ? o3 : null;
        } }), n3;
      })(this, e3, t3);
    }, getElementById: function(e3) {
      var t3 = null;
      return z2(this.documentElement, function(r3) {
        if (r3.nodeType == C2 && r3.getAttribute("id") == e3) return t3 = r3, true;
      }), t3;
    }, createElement: function(e3) {
      var t3 = new pe2(c2);
      return t3.ownerDocument = this, "html" === this.type && (e3 = e3.toLowerCase()), r2(this.contentType) && (t3.namespaceURI = l2.HTML), t3.nodeName = e3, t3.tagName = e3, t3.localName = e3, t3.childNodes = new k2(), (t3.attributes = new H2())._ownerElement = t3, t3;
    }, createDocumentFragment: function() {
      var e3 = new Te2(c2);
      return e3.ownerDocument = this, e3.childNodes = new k2(), e3;
    }, createTextNode: function(e3) {
      var t3 = new ge2(c2);
      return t3.ownerDocument = this, t3.childNodes = new k2(), t3.appendData(e3), t3;
    }, createComment: function(e3) {
      var t3 = new we2(c2);
      return t3.ownerDocument = this, t3.childNodes = new k2(), t3.appendData(e3), t3;
    }, createCDATASection: function(e3) {
      if (-1 !== e3.indexOf("]]>")) throw new h2(h2.INVALID_CHARACTER_ERR, 'data contains "]]>"');
      var t3 = new Ee2(c2);
      return t3.ownerDocument = this, t3.childNodes = new k2(), t3.appendData(e3), t3;
    }, createProcessingInstruction: function(e3, t3) {
      var r3 = new Ne2(c2);
      return r3.ownerDocument = this, r3.childNodes = new k2(), r3.nodeName = r3.target = e3, r3.nodeValue = r3.data = t3, r3;
    }, createAttribute: function(e3) {
      if (!m2.QName_exact.test(e3)) throw new h2(h2.INVALID_CHARACTER_ERR, 'invalid character in name "' + e3 + '"');
      return "html" === this.type && (e3 = e3.toLowerCase()), this._createAttribute(e3);
    }, _createAttribute: function(e3) {
      var t3 = new fe2(c2);
      return t3.ownerDocument = this, t3.childNodes = new k2(), t3.name = e3, t3.nodeName = e3, t3.localName = e3, t3.specified = true, t3;
    }, createEntityReference: function(e3) {
      if (!m2.Name.test(e3)) throw new h2(h2.INVALID_CHARACTER_ERR, 'not a valid xml name "' + e3 + '"');
      if ("html" === this.type) throw new h2("document is an html document", d2.NotSupportedError);
      var t3 = new Ce2(c2);
      return t3.ownerDocument = this, t3.childNodes = new k2(), t3.nodeName = e3, t3;
    }, createElementNS: function(e3, t3) {
      var r3 = E2(e3, t3), n3 = new pe2(c2), a3 = n3.attributes = new H2();
      return n3.childNodes = new k2(), n3.ownerDocument = this, n3.nodeName = t3, n3.tagName = t3, n3.namespaceURI = r3[0], n3.prefix = r3[1], n3.localName = r3[2], a3._ownerElement = n3, n3;
    }, createAttributeNS: function(e3, t3) {
      var r3 = E2(e3, t3), n3 = new fe2(c2);
      return n3.ownerDocument = this, n3.childNodes = new k2(), n3.nodeName = t3, n3.name = t3, n3.specified = true, n3.namespaceURI = r3[0], n3.prefix = r3[1], n3.localName = r3[2], n3;
    } }, v2(Q2, X2), pe2.prototype = { nodeType: C2, attributes: null, getQualifiedName: function() {
      return this.prefix ? this.prefix + ":" + this.localName : this.localName;
    }, _isInHTMLDocumentAndNamespace: function() {
      return "html" === this.ownerDocument.type && this.namespaceURI === l2.HTML;
    }, hasAttributes: function() {
      return !(!this.attributes || !this.attributes.length);
    }, hasAttribute: function(e3) {
      return !!this.getAttributeNode(e3);
    }, getAttribute: function(e3) {
      var t3 = this.getAttributeNode(e3);
      return t3 ? t3.value : null;
    }, getAttributeNode: function(e3) {
      return this._isInHTMLDocumentAndNamespace() && (e3 = e3.toLowerCase()), this.attributes.getNamedItem(e3);
    }, setAttribute: function(e3, t3) {
      this._isInHTMLDocumentAndNamespace() && (e3 = e3.toLowerCase());
      var r3 = this.getAttributeNode(e3);
      r3 ? r3.value = r3.nodeValue = "" + t3 : ((r3 = this.ownerDocument._createAttribute(e3)).value = r3.nodeValue = "" + t3, this.setAttributeNode(r3));
    }, removeAttribute: function(e3) {
      var t3 = this.getAttributeNode(e3);
      t3 && this.removeAttributeNode(t3);
    }, setAttributeNode: function(e3) {
      return this.attributes.setNamedItem(e3);
    }, setAttributeNodeNS: function(e3) {
      return this.attributes.setNamedItemNS(e3);
    }, removeAttributeNode: function(e3) {
      return this.attributes.removeNamedItem(e3.nodeName);
    }, removeAttributeNS: function(e3, t3) {
      var r3 = this.getAttributeNodeNS(e3, t3);
      r3 && this.removeAttributeNode(r3);
    }, hasAttributeNS: function(e3, t3) {
      return null != this.getAttributeNodeNS(e3, t3);
    }, getAttributeNS: function(e3, t3) {
      var r3 = this.getAttributeNodeNS(e3, t3);
      return r3 ? r3.value : null;
    }, setAttributeNS: function(e3, t3, r3) {
      var n3 = E2(e3, t3)[2], a3 = this.getAttributeNodeNS(e3, n3);
      a3 ? a3.value = a3.nodeValue = "" + r3 : ((a3 = this.ownerDocument.createAttributeNS(e3, t3)).value = a3.nodeValue = "" + r3, this.setAttributeNode(a3));
    }, getAttributeNodeNS: function(e3, t3) {
      return this.attributes.getNamedItemNS(e3, t3);
    }, getElementsByClassName: function(e3) {
      var t3 = g2(e3);
      return new U2(this, function(r3) {
        var n3 = [];
        return t3.length > 0 && z2(r3, function(a3) {
          if (a3 !== r3 && a3.nodeType === C2) {
            var o3 = a3.getAttribute("class");
            if (o3) {
              var i3 = e3 === o3;
              if (!i3) {
                var s3 = g2(o3);
                i3 = t3.every((l3 = s3, function(e4) {
                  return l3 && -1 !== l3.indexOf(e4);
                }));
              }
              i3 && n3.push(a3);
            }
          }
          var l3;
        }), n3;
      });
    }, getElementsByTagName: function(e3) {
      var t3 = "html" === (this.nodeType === I2 ? this : this.ownerDocument).type, r3 = e3.toLowerCase();
      return new U2(this, function(n3) {
        var a3 = [];
        return z2(n3, function(o3) {
          o3 !== n3 && o3.nodeType === C2 && (("*" === e3 || o3.getQualifiedName() === (t3 && o3.namespaceURI === l2.HTML ? r3 : e3)) && a3.push(o3));
        }), a3;
      });
    }, getElementsByTagNameNS: function(e3, t3) {
      return new U2(this, function(r3) {
        var n3 = [];
        return z2(r3, function(a3) {
          a3 === r3 || a3.nodeType !== C2 || "*" !== e3 && a3.namespaceURI !== e3 || "*" !== t3 && a3.localName != t3 || n3.push(a3);
        }), n3;
      });
    } }, Q2.prototype.getElementsByClassName = pe2.prototype.getElementsByClassName, Q2.prototype.getElementsByTagName = pe2.prototype.getElementsByTagName, Q2.prototype.getElementsByTagNameNS = pe2.prototype.getElementsByTagNameNS, v2(pe2, X2), fe2.prototype.nodeType = T2, v2(fe2, X2), xe2.prototype = { data: "", substringData: function(e3, t3) {
      return this.data.substring(e3, e3 + t3);
    }, appendData: function(e3) {
      e3 = this.data + e3, this.nodeValue = this.data = e3, this.length = e3.length;
    }, insertData: function(e3, t3) {
      this.replaceData(e3, 0, t3);
    }, deleteData: function(e3, t3) {
      this.replaceData(e3, t3, "");
    }, replaceData: function(e3, t3, r3) {
      r3 = this.data.substring(0, e3) + r3 + this.data.substring(e3 + t3), this.nodeValue = this.data = r3, this.length = r3.length;
    } }, v2(xe2, X2), ge2.prototype = { nodeName: "#text", nodeType: N2, splitText: function(e3) {
      var t3 = this.data, r3 = t3.substring(e3);
      t3 = t3.substring(0, e3), this.data = this.nodeValue = t3, this.length = t3.length;
      var n3 = this.ownerDocument.createTextNode(r3);
      return this.parentNode && this.parentNode.insertBefore(n3, this.nextSibling), n3;
    } }, v2(ge2, xe2), we2.prototype = { nodeName: "#comment", nodeType: S2 }, v2(we2, xe2), Ee2.prototype = { nodeName: "#cdata-section", nodeType: _2 }, v2(Ee2, ge2), be2.prototype.nodeType = O2, v2(be2, X2), ve2.prototype.nodeType = R2, v2(ve2, X2), Ae2.prototype.nodeType = y2, v2(Ae2, X2), Ce2.prototype.nodeType = D2, v2(Ce2, X2), Te2.prototype.nodeName = "#document-fragment", Te2.prototype.nodeType = L2, v2(Te2, X2), Ne2.prototype.nodeType = q2, v2(Ne2, xe2), _e2.prototype.serializeToString = function(e3, t3) {
      return De.call(e3, t3);
    }, X2.prototype.toString = De;
    try {
      Object.defineProperty && (Object.defineProperty(U2.prototype, "length", { get: function() {
        return P2(this), this.$$length;
      } }), Object.defineProperty(X2.prototype, "textContent", { get: function() {
        if (this.nodeType === C2 || this.nodeType === L2) {
          var e3 = [];
          return W2(this, null, { enter: function(t3) {
            return t3.nodeType === C2 || t3.nodeType === L2 || (t3.nodeType === q2 || t3.nodeType === S2 ? null : void e3.push(t3.nodeValue));
          } }), e3.join("");
        }
        return this.nodeValue;
      }, set: function(e3) {
        switch (this.nodeType) {
          case C2:
          case L2:
            for (; this.firstChild; ) this.removeChild(this.firstChild);
            (e3 || String(e3)) && this.appendChild(this.ownerDocument.createTextNode(e3));
            break;
          default:
            this.data = e3, this.value = e3, this.nodeValue = e3;
        }
      } }), Object.defineProperty(pe2.prototype, "children", { get: function() {
        return new U2(this, Le);
      } }), Object.defineProperty(Q2.prototype, "children", { get: function() {
        return new U2(this, Le);
      } }), Object.defineProperty(Te2.prototype, "children", { get: function() {
        return new U2(this, Le);
      } }), Oe = function(e3, t3, r3) {
        e3["$$" + t3] = r3;
      });
    } catch (e3) {
    }
    return ce._updateLiveList = P2, ce.Attr = fe2, ce.CDATASection = Ee2, ce.CharacterData = xe2, ce.Comment = we2, ce.Document = Q2, ce.DocumentFragment = Te2, ce.DocumentType = be2, ce.DOMImplementation = Y2, ce.Element = pe2, ce.Entity = Ae2, ce.EntityReference = Ce2, ce.LiveNodeList = U2, ce.NamedNodeMap = H2, ce.Node = X2, ce.NodeList = k2, ce.Notation = ve2, ce.Text = ge2, ce.ProcessingInstruction = Ne2, ce.walkDOM = W2, ce.XMLSerializer = _e2, ce;
  }
  var me, pe = {}, fe = {};
  function xe() {
    return me || (me = 1, (function(e2) {
      var t2 = ne().freeze;
      e2.XML_ENTITIES = t2({ amp: "&", apos: "'", gt: ">", lt: "<", quot: '"' }), e2.HTML_ENTITIES = t2({ Aacute: "\xC1", aacute: "\xE1", Abreve: "\u0102", abreve: "\u0103", ac: "\u223E", acd: "\u223F", acE: "\u223E\u0333", Acirc: "\xC2", acirc: "\xE2", acute: "\xB4", Acy: "\u0410", acy: "\u0430", AElig: "\xC6", aelig: "\xE6", af: "\u2061", Afr: "\u{1D504}", afr: "\u{1D51E}", Agrave: "\xC0", agrave: "\xE0", alefsym: "\u2135", aleph: "\u2135", Alpha: "\u0391", alpha: "\u03B1", Amacr: "\u0100", amacr: "\u0101", amalg: "\u2A3F", AMP: "&", amp: "&", And: "\u2A53", and: "\u2227", andand: "\u2A55", andd: "\u2A5C", andslope: "\u2A58", andv: "\u2A5A", ang: "\u2220", ange: "\u29A4", angle: "\u2220", angmsd: "\u2221", angmsdaa: "\u29A8", angmsdab: "\u29A9", angmsdac: "\u29AA", angmsdad: "\u29AB", angmsdae: "\u29AC", angmsdaf: "\u29AD", angmsdag: "\u29AE", angmsdah: "\u29AF", angrt: "\u221F", angrtvb: "\u22BE", angrtvbd: "\u299D", angsph: "\u2222", angst: "\xC5", angzarr: "\u237C", Aogon: "\u0104", aogon: "\u0105", Aopf: "\u{1D538}", aopf: "\u{1D552}", ap: "\u2248", apacir: "\u2A6F", apE: "\u2A70", ape: "\u224A", apid: "\u224B", apos: "'", ApplyFunction: "\u2061", approx: "\u2248", approxeq: "\u224A", Aring: "\xC5", aring: "\xE5", Ascr: "\u{1D49C}", ascr: "\u{1D4B6}", Assign: "\u2254", ast: "*", asymp: "\u2248", asympeq: "\u224D", Atilde: "\xC3", atilde: "\xE3", Auml: "\xC4", auml: "\xE4", awconint: "\u2233", awint: "\u2A11", backcong: "\u224C", backepsilon: "\u03F6", backprime: "\u2035", backsim: "\u223D", backsimeq: "\u22CD", Backslash: "\u2216", Barv: "\u2AE7", barvee: "\u22BD", Barwed: "\u2306", barwed: "\u2305", barwedge: "\u2305", bbrk: "\u23B5", bbrktbrk: "\u23B6", bcong: "\u224C", Bcy: "\u0411", bcy: "\u0431", bdquo: "\u201E", becaus: "\u2235", Because: "\u2235", because: "\u2235", bemptyv: "\u29B0", bepsi: "\u03F6", bernou: "\u212C", Bernoullis: "\u212C", Beta: "\u0392", beta: "\u03B2", beth: "\u2136", between: "\u226C", Bfr: "\u{1D505}", bfr: "\u{1D51F}", bigcap: "\u22C2", bigcirc: "\u25EF", bigcup: "\u22C3", bigodot: "\u2A00", bigoplus: "\u2A01", bigotimes: "\u2A02", bigsqcup: "\u2A06", bigstar: "\u2605", bigtriangledown: "\u25BD", bigtriangleup: "\u25B3", biguplus: "\u2A04", bigvee: "\u22C1", bigwedge: "\u22C0", bkarow: "\u290D", blacklozenge: "\u29EB", blacksquare: "\u25AA", blacktriangle: "\u25B4", blacktriangledown: "\u25BE", blacktriangleleft: "\u25C2", blacktriangleright: "\u25B8", blank: "\u2423", blk12: "\u2592", blk14: "\u2591", blk34: "\u2593", block: "\u2588", bne: "=\u20E5", bnequiv: "\u2261\u20E5", bNot: "\u2AED", bnot: "\u2310", Bopf: "\u{1D539}", bopf: "\u{1D553}", bot: "\u22A5", bottom: "\u22A5", bowtie: "\u22C8", boxbox: "\u29C9", boxDL: "\u2557", boxDl: "\u2556", boxdL: "\u2555", boxdl: "\u2510", boxDR: "\u2554", boxDr: "\u2553", boxdR: "\u2552", boxdr: "\u250C", boxH: "\u2550", boxh: "\u2500", boxHD: "\u2566", boxHd: "\u2564", boxhD: "\u2565", boxhd: "\u252C", boxHU: "\u2569", boxHu: "\u2567", boxhU: "\u2568", boxhu: "\u2534", boxminus: "\u229F", boxplus: "\u229E", boxtimes: "\u22A0", boxUL: "\u255D", boxUl: "\u255C", boxuL: "\u255B", boxul: "\u2518", boxUR: "\u255A", boxUr: "\u2559", boxuR: "\u2558", boxur: "\u2514", boxV: "\u2551", boxv: "\u2502", boxVH: "\u256C", boxVh: "\u256B", boxvH: "\u256A", boxvh: "\u253C", boxVL: "\u2563", boxVl: "\u2562", boxvL: "\u2561", boxvl: "\u2524", boxVR: "\u2560", boxVr: "\u255F", boxvR: "\u255E", boxvr: "\u251C", bprime: "\u2035", Breve: "\u02D8", breve: "\u02D8", brvbar: "\xA6", Bscr: "\u212C", bscr: "\u{1D4B7}", bsemi: "\u204F", bsim: "\u223D", bsime: "\u22CD", bsol: "\\", bsolb: "\u29C5", bsolhsub: "\u27C8", bull: "\u2022", bullet: "\u2022", bump: "\u224E", bumpE: "\u2AAE", bumpe: "\u224F", Bumpeq: "\u224E", bumpeq: "\u224F", Cacute: "\u0106", cacute: "\u0107", Cap: "\u22D2", cap: "\u2229", capand: "\u2A44", capbrcup: "\u2A49", capcap: "\u2A4B", capcup: "\u2A47", capdot: "\u2A40", CapitalDifferentialD: "\u2145", caps: "\u2229\uFE00", caret: "\u2041", caron: "\u02C7", Cayleys: "\u212D", ccaps: "\u2A4D", Ccaron: "\u010C", ccaron: "\u010D", Ccedil: "\xC7", ccedil: "\xE7", Ccirc: "\u0108", ccirc: "\u0109", Cconint: "\u2230", ccups: "\u2A4C", ccupssm: "\u2A50", Cdot: "\u010A", cdot: "\u010B", cedil: "\xB8", Cedilla: "\xB8", cemptyv: "\u29B2", cent: "\xA2", CenterDot: "\xB7", centerdot: "\xB7", Cfr: "\u212D", cfr: "\u{1D520}", CHcy: "\u0427", chcy: "\u0447", check: "\u2713", checkmark: "\u2713", Chi: "\u03A7", chi: "\u03C7", cir: "\u25CB", circ: "\u02C6", circeq: "\u2257", circlearrowleft: "\u21BA", circlearrowright: "\u21BB", circledast: "\u229B", circledcirc: "\u229A", circleddash: "\u229D", CircleDot: "\u2299", circledR: "\xAE", circledS: "\u24C8", CircleMinus: "\u2296", CirclePlus: "\u2295", CircleTimes: "\u2297", cirE: "\u29C3", cire: "\u2257", cirfnint: "\u2A10", cirmid: "\u2AEF", cirscir: "\u29C2", ClockwiseContourIntegral: "\u2232", CloseCurlyDoubleQuote: "\u201D", CloseCurlyQuote: "\u2019", clubs: "\u2663", clubsuit: "\u2663", Colon: "\u2237", colon: ":", Colone: "\u2A74", colone: "\u2254", coloneq: "\u2254", comma: ",", commat: "@", comp: "\u2201", compfn: "\u2218", complement: "\u2201", complexes: "\u2102", cong: "\u2245", congdot: "\u2A6D", Congruent: "\u2261", Conint: "\u222F", conint: "\u222E", ContourIntegral: "\u222E", Copf: "\u2102", copf: "\u{1D554}", coprod: "\u2210", Coproduct: "\u2210", COPY: "\xA9", copy: "\xA9", copysr: "\u2117", CounterClockwiseContourIntegral: "\u2233", crarr: "\u21B5", Cross: "\u2A2F", cross: "\u2717", Cscr: "\u{1D49E}", cscr: "\u{1D4B8}", csub: "\u2ACF", csube: "\u2AD1", csup: "\u2AD0", csupe: "\u2AD2", ctdot: "\u22EF", cudarrl: "\u2938", cudarrr: "\u2935", cuepr: "\u22DE", cuesc: "\u22DF", cularr: "\u21B6", cularrp: "\u293D", Cup: "\u22D3", cup: "\u222A", cupbrcap: "\u2A48", CupCap: "\u224D", cupcap: "\u2A46", cupcup: "\u2A4A", cupdot: "\u228D", cupor: "\u2A45", cups: "\u222A\uFE00", curarr: "\u21B7", curarrm: "\u293C", curlyeqprec: "\u22DE", curlyeqsucc: "\u22DF", curlyvee: "\u22CE", curlywedge: "\u22CF", curren: "\xA4", curvearrowleft: "\u21B6", curvearrowright: "\u21B7", cuvee: "\u22CE", cuwed: "\u22CF", cwconint: "\u2232", cwint: "\u2231", cylcty: "\u232D", Dagger: "\u2021", dagger: "\u2020", daleth: "\u2138", Darr: "\u21A1", dArr: "\u21D3", darr: "\u2193", dash: "\u2010", Dashv: "\u2AE4", dashv: "\u22A3", dbkarow: "\u290F", dblac: "\u02DD", Dcaron: "\u010E", dcaron: "\u010F", Dcy: "\u0414", dcy: "\u0434", DD: "\u2145", dd: "\u2146", ddagger: "\u2021", ddarr: "\u21CA", DDotrahd: "\u2911", ddotseq: "\u2A77", deg: "\xB0", Del: "\u2207", Delta: "\u0394", delta: "\u03B4", demptyv: "\u29B1", dfisht: "\u297F", Dfr: "\u{1D507}", dfr: "\u{1D521}", dHar: "\u2965", dharl: "\u21C3", dharr: "\u21C2", DiacriticalAcute: "\xB4", DiacriticalDot: "\u02D9", DiacriticalDoubleAcute: "\u02DD", DiacriticalGrave: "`", DiacriticalTilde: "\u02DC", diam: "\u22C4", Diamond: "\u22C4", diamond: "\u22C4", diamondsuit: "\u2666", diams: "\u2666", die: "\xA8", DifferentialD: "\u2146", digamma: "\u03DD", disin: "\u22F2", div: "\xF7", divide: "\xF7", divideontimes: "\u22C7", divonx: "\u22C7", DJcy: "\u0402", djcy: "\u0452", dlcorn: "\u231E", dlcrop: "\u230D", dollar: "$", Dopf: "\u{1D53B}", dopf: "\u{1D555}", Dot: "\xA8", dot: "\u02D9", DotDot: "\u20DC", doteq: "\u2250", doteqdot: "\u2251", DotEqual: "\u2250", dotminus: "\u2238", dotplus: "\u2214", dotsquare: "\u22A1", doublebarwedge: "\u2306", DoubleContourIntegral: "\u222F", DoubleDot: "\xA8", DoubleDownArrow: "\u21D3", DoubleLeftArrow: "\u21D0", DoubleLeftRightArrow: "\u21D4", DoubleLeftTee: "\u2AE4", DoubleLongLeftArrow: "\u27F8", DoubleLongLeftRightArrow: "\u27FA", DoubleLongRightArrow: "\u27F9", DoubleRightArrow: "\u21D2", DoubleRightTee: "\u22A8", DoubleUpArrow: "\u21D1", DoubleUpDownArrow: "\u21D5", DoubleVerticalBar: "\u2225", DownArrow: "\u2193", Downarrow: "\u21D3", downarrow: "\u2193", DownArrowBar: "\u2913", DownArrowUpArrow: "\u21F5", DownBreve: "\u0311", downdownarrows: "\u21CA", downharpoonleft: "\u21C3", downharpoonright: "\u21C2", DownLeftRightVector: "\u2950", DownLeftTeeVector: "\u295E", DownLeftVector: "\u21BD", DownLeftVectorBar: "\u2956", DownRightTeeVector: "\u295F", DownRightVector: "\u21C1", DownRightVectorBar: "\u2957", DownTee: "\u22A4", DownTeeArrow: "\u21A7", drbkarow: "\u2910", drcorn: "\u231F", drcrop: "\u230C", Dscr: "\u{1D49F}", dscr: "\u{1D4B9}", DScy: "\u0405", dscy: "\u0455", dsol: "\u29F6", Dstrok: "\u0110", dstrok: "\u0111", dtdot: "\u22F1", dtri: "\u25BF", dtrif: "\u25BE", duarr: "\u21F5", duhar: "\u296F", dwangle: "\u29A6", DZcy: "\u040F", dzcy: "\u045F", dzigrarr: "\u27FF", Eacute: "\xC9", eacute: "\xE9", easter: "\u2A6E", Ecaron: "\u011A", ecaron: "\u011B", ecir: "\u2256", Ecirc: "\xCA", ecirc: "\xEA", ecolon: "\u2255", Ecy: "\u042D", ecy: "\u044D", eDDot: "\u2A77", Edot: "\u0116", eDot: "\u2251", edot: "\u0117", ee: "\u2147", efDot: "\u2252", Efr: "\u{1D508}", efr: "\u{1D522}", eg: "\u2A9A", Egrave: "\xC8", egrave: "\xE8", egs: "\u2A96", egsdot: "\u2A98", el: "\u2A99", Element: "\u2208", elinters: "\u23E7", ell: "\u2113", els: "\u2A95", elsdot: "\u2A97", Emacr: "\u0112", emacr: "\u0113", empty: "\u2205", emptyset: "\u2205", EmptySmallSquare: "\u25FB", emptyv: "\u2205", EmptyVerySmallSquare: "\u25AB", emsp: "\u2003", emsp13: "\u2004", emsp14: "\u2005", ENG: "\u014A", eng: "\u014B", ensp: "\u2002", Eogon: "\u0118", eogon: "\u0119", Eopf: "\u{1D53C}", eopf: "\u{1D556}", epar: "\u22D5", eparsl: "\u29E3", eplus: "\u2A71", epsi: "\u03B5", Epsilon: "\u0395", epsilon: "\u03B5", epsiv: "\u03F5", eqcirc: "\u2256", eqcolon: "\u2255", eqsim: "\u2242", eqslantgtr: "\u2A96", eqslantless: "\u2A95", Equal: "\u2A75", equals: "=", EqualTilde: "\u2242", equest: "\u225F", Equilibrium: "\u21CC", equiv: "\u2261", equivDD: "\u2A78", eqvparsl: "\u29E5", erarr: "\u2971", erDot: "\u2253", Escr: "\u2130", escr: "\u212F", esdot: "\u2250", Esim: "\u2A73", esim: "\u2242", Eta: "\u0397", eta: "\u03B7", ETH: "\xD0", eth: "\xF0", Euml: "\xCB", euml: "\xEB", euro: "\u20AC", excl: "!", exist: "\u2203", Exists: "\u2203", expectation: "\u2130", ExponentialE: "\u2147", exponentiale: "\u2147", fallingdotseq: "\u2252", Fcy: "\u0424", fcy: "\u0444", female: "\u2640", ffilig: "\uFB03", fflig: "\uFB00", ffllig: "\uFB04", Ffr: "\u{1D509}", ffr: "\u{1D523}", filig: "\uFB01", FilledSmallSquare: "\u25FC", FilledVerySmallSquare: "\u25AA", fjlig: "fj", flat: "\u266D", fllig: "\uFB02", fltns: "\u25B1", fnof: "\u0192", Fopf: "\u{1D53D}", fopf: "\u{1D557}", ForAll: "\u2200", forall: "\u2200", fork: "\u22D4", forkv: "\u2AD9", Fouriertrf: "\u2131", fpartint: "\u2A0D", frac12: "\xBD", frac13: "\u2153", frac14: "\xBC", frac15: "\u2155", frac16: "\u2159", frac18: "\u215B", frac23: "\u2154", frac25: "\u2156", frac34: "\xBE", frac35: "\u2157", frac38: "\u215C", frac45: "\u2158", frac56: "\u215A", frac58: "\u215D", frac78: "\u215E", frasl: "\u2044", frown: "\u2322", Fscr: "\u2131", fscr: "\u{1D4BB}", gacute: "\u01F5", Gamma: "\u0393", gamma: "\u03B3", Gammad: "\u03DC", gammad: "\u03DD", gap: "\u2A86", Gbreve: "\u011E", gbreve: "\u011F", Gcedil: "\u0122", Gcirc: "\u011C", gcirc: "\u011D", Gcy: "\u0413", gcy: "\u0433", Gdot: "\u0120", gdot: "\u0121", gE: "\u2267", ge: "\u2265", gEl: "\u2A8C", gel: "\u22DB", geq: "\u2265", geqq: "\u2267", geqslant: "\u2A7E", ges: "\u2A7E", gescc: "\u2AA9", gesdot: "\u2A80", gesdoto: "\u2A82", gesdotol: "\u2A84", gesl: "\u22DB\uFE00", gesles: "\u2A94", Gfr: "\u{1D50A}", gfr: "\u{1D524}", Gg: "\u22D9", gg: "\u226B", ggg: "\u22D9", gimel: "\u2137", GJcy: "\u0403", gjcy: "\u0453", gl: "\u2277", gla: "\u2AA5", glE: "\u2A92", glj: "\u2AA4", gnap: "\u2A8A", gnapprox: "\u2A8A", gnE: "\u2269", gne: "\u2A88", gneq: "\u2A88", gneqq: "\u2269", gnsim: "\u22E7", Gopf: "\u{1D53E}", gopf: "\u{1D558}", grave: "`", GreaterEqual: "\u2265", GreaterEqualLess: "\u22DB", GreaterFullEqual: "\u2267", GreaterGreater: "\u2AA2", GreaterLess: "\u2277", GreaterSlantEqual: "\u2A7E", GreaterTilde: "\u2273", Gscr: "\u{1D4A2}", gscr: "\u210A", gsim: "\u2273", gsime: "\u2A8E", gsiml: "\u2A90", Gt: "\u226B", GT: ">", gt: ">", gtcc: "\u2AA7", gtcir: "\u2A7A", gtdot: "\u22D7", gtlPar: "\u2995", gtquest: "\u2A7C", gtrapprox: "\u2A86", gtrarr: "\u2978", gtrdot: "\u22D7", gtreqless: "\u22DB", gtreqqless: "\u2A8C", gtrless: "\u2277", gtrsim: "\u2273", gvertneqq: "\u2269\uFE00", gvnE: "\u2269\uFE00", Hacek: "\u02C7", hairsp: "\u200A", half: "\xBD", hamilt: "\u210B", HARDcy: "\u042A", hardcy: "\u044A", hArr: "\u21D4", harr: "\u2194", harrcir: "\u2948", harrw: "\u21AD", Hat: "^", hbar: "\u210F", Hcirc: "\u0124", hcirc: "\u0125", hearts: "\u2665", heartsuit: "\u2665", hellip: "\u2026", hercon: "\u22B9", Hfr: "\u210C", hfr: "\u{1D525}", HilbertSpace: "\u210B", hksearow: "\u2925", hkswarow: "\u2926", hoarr: "\u21FF", homtht: "\u223B", hookleftarrow: "\u21A9", hookrightarrow: "\u21AA", Hopf: "\u210D", hopf: "\u{1D559}", horbar: "\u2015", HorizontalLine: "\u2500", Hscr: "\u210B", hscr: "\u{1D4BD}", hslash: "\u210F", Hstrok: "\u0126", hstrok: "\u0127", HumpDownHump: "\u224E", HumpEqual: "\u224F", hybull: "\u2043", hyphen: "\u2010", Iacute: "\xCD", iacute: "\xED", ic: "\u2063", Icirc: "\xCE", icirc: "\xEE", Icy: "\u0418", icy: "\u0438", Idot: "\u0130", IEcy: "\u0415", iecy: "\u0435", iexcl: "\xA1", iff: "\u21D4", Ifr: "\u2111", ifr: "\u{1D526}", Igrave: "\xCC", igrave: "\xEC", ii: "\u2148", iiiint: "\u2A0C", iiint: "\u222D", iinfin: "\u29DC", iiota: "\u2129", IJlig: "\u0132", ijlig: "\u0133", Im: "\u2111", Imacr: "\u012A", imacr: "\u012B", image: "\u2111", ImaginaryI: "\u2148", imagline: "\u2110", imagpart: "\u2111", imath: "\u0131", imof: "\u22B7", imped: "\u01B5", Implies: "\u21D2", in: "\u2208", incare: "\u2105", infin: "\u221E", infintie: "\u29DD", inodot: "\u0131", Int: "\u222C", int: "\u222B", intcal: "\u22BA", integers: "\u2124", Integral: "\u222B", intercal: "\u22BA", Intersection: "\u22C2", intlarhk: "\u2A17", intprod: "\u2A3C", InvisibleComma: "\u2063", InvisibleTimes: "\u2062", IOcy: "\u0401", iocy: "\u0451", Iogon: "\u012E", iogon: "\u012F", Iopf: "\u{1D540}", iopf: "\u{1D55A}", Iota: "\u0399", iota: "\u03B9", iprod: "\u2A3C", iquest: "\xBF", Iscr: "\u2110", iscr: "\u{1D4BE}", isin: "\u2208", isindot: "\u22F5", isinE: "\u22F9", isins: "\u22F4", isinsv: "\u22F3", isinv: "\u2208", it: "\u2062", Itilde: "\u0128", itilde: "\u0129", Iukcy: "\u0406", iukcy: "\u0456", Iuml: "\xCF", iuml: "\xEF", Jcirc: "\u0134", jcirc: "\u0135", Jcy: "\u0419", jcy: "\u0439", Jfr: "\u{1D50D}", jfr: "\u{1D527}", jmath: "\u0237", Jopf: "\u{1D541}", jopf: "\u{1D55B}", Jscr: "\u{1D4A5}", jscr: "\u{1D4BF}", Jsercy: "\u0408", jsercy: "\u0458", Jukcy: "\u0404", jukcy: "\u0454", Kappa: "\u039A", kappa: "\u03BA", kappav: "\u03F0", Kcedil: "\u0136", kcedil: "\u0137", Kcy: "\u041A", kcy: "\u043A", Kfr: "\u{1D50E}", kfr: "\u{1D528}", kgreen: "\u0138", KHcy: "\u0425", khcy: "\u0445", KJcy: "\u040C", kjcy: "\u045C", Kopf: "\u{1D542}", kopf: "\u{1D55C}", Kscr: "\u{1D4A6}", kscr: "\u{1D4C0}", lAarr: "\u21DA", Lacute: "\u0139", lacute: "\u013A", laemptyv: "\u29B4", lagran: "\u2112", Lambda: "\u039B", lambda: "\u03BB", Lang: "\u27EA", lang: "\u27E8", langd: "\u2991", langle: "\u27E8", lap: "\u2A85", Laplacetrf: "\u2112", laquo: "\xAB", Larr: "\u219E", lArr: "\u21D0", larr: "\u2190", larrb: "\u21E4", larrbfs: "\u291F", larrfs: "\u291D", larrhk: "\u21A9", larrlp: "\u21AB", larrpl: "\u2939", larrsim: "\u2973", larrtl: "\u21A2", lat: "\u2AAB", lAtail: "\u291B", latail: "\u2919", late: "\u2AAD", lates: "\u2AAD\uFE00", lBarr: "\u290E", lbarr: "\u290C", lbbrk: "\u2772", lbrace: "{", lbrack: "[", lbrke: "\u298B", lbrksld: "\u298F", lbrkslu: "\u298D", Lcaron: "\u013D", lcaron: "\u013E", Lcedil: "\u013B", lcedil: "\u013C", lceil: "\u2308", lcub: "{", Lcy: "\u041B", lcy: "\u043B", ldca: "\u2936", ldquo: "\u201C", ldquor: "\u201E", ldrdhar: "\u2967", ldrushar: "\u294B", ldsh: "\u21B2", lE: "\u2266", le: "\u2264", LeftAngleBracket: "\u27E8", LeftArrow: "\u2190", Leftarrow: "\u21D0", leftarrow: "\u2190", LeftArrowBar: "\u21E4", LeftArrowRightArrow: "\u21C6", leftarrowtail: "\u21A2", LeftCeiling: "\u2308", LeftDoubleBracket: "\u27E6", LeftDownTeeVector: "\u2961", LeftDownVector: "\u21C3", LeftDownVectorBar: "\u2959", LeftFloor: "\u230A", leftharpoondown: "\u21BD", leftharpoonup: "\u21BC", leftleftarrows: "\u21C7", LeftRightArrow: "\u2194", Leftrightarrow: "\u21D4", leftrightarrow: "\u2194", leftrightarrows: "\u21C6", leftrightharpoons: "\u21CB", leftrightsquigarrow: "\u21AD", LeftRightVector: "\u294E", LeftTee: "\u22A3", LeftTeeArrow: "\u21A4", LeftTeeVector: "\u295A", leftthreetimes: "\u22CB", LeftTriangle: "\u22B2", LeftTriangleBar: "\u29CF", LeftTriangleEqual: "\u22B4", LeftUpDownVector: "\u2951", LeftUpTeeVector: "\u2960", LeftUpVector: "\u21BF", LeftUpVectorBar: "\u2958", LeftVector: "\u21BC", LeftVectorBar: "\u2952", lEg: "\u2A8B", leg: "\u22DA", leq: "\u2264", leqq: "\u2266", leqslant: "\u2A7D", les: "\u2A7D", lescc: "\u2AA8", lesdot: "\u2A7F", lesdoto: "\u2A81", lesdotor: "\u2A83", lesg: "\u22DA\uFE00", lesges: "\u2A93", lessapprox: "\u2A85", lessdot: "\u22D6", lesseqgtr: "\u22DA", lesseqqgtr: "\u2A8B", LessEqualGreater: "\u22DA", LessFullEqual: "\u2266", LessGreater: "\u2276", lessgtr: "\u2276", LessLess: "\u2AA1", lesssim: "\u2272", LessSlantEqual: "\u2A7D", LessTilde: "\u2272", lfisht: "\u297C", lfloor: "\u230A", Lfr: "\u{1D50F}", lfr: "\u{1D529}", lg: "\u2276", lgE: "\u2A91", lHar: "\u2962", lhard: "\u21BD", lharu: "\u21BC", lharul: "\u296A", lhblk: "\u2584", LJcy: "\u0409", ljcy: "\u0459", Ll: "\u22D8", ll: "\u226A", llarr: "\u21C7", llcorner: "\u231E", Lleftarrow: "\u21DA", llhard: "\u296B", lltri: "\u25FA", Lmidot: "\u013F", lmidot: "\u0140", lmoust: "\u23B0", lmoustache: "\u23B0", lnap: "\u2A89", lnapprox: "\u2A89", lnE: "\u2268", lne: "\u2A87", lneq: "\u2A87", lneqq: "\u2268", lnsim: "\u22E6", loang: "\u27EC", loarr: "\u21FD", lobrk: "\u27E6", LongLeftArrow: "\u27F5", Longleftarrow: "\u27F8", longleftarrow: "\u27F5", LongLeftRightArrow: "\u27F7", Longleftrightarrow: "\u27FA", longleftrightarrow: "\u27F7", longmapsto: "\u27FC", LongRightArrow: "\u27F6", Longrightarrow: "\u27F9", longrightarrow: "\u27F6", looparrowleft: "\u21AB", looparrowright: "\u21AC", lopar: "\u2985", Lopf: "\u{1D543}", lopf: "\u{1D55D}", loplus: "\u2A2D", lotimes: "\u2A34", lowast: "\u2217", lowbar: "_", LowerLeftArrow: "\u2199", LowerRightArrow: "\u2198", loz: "\u25CA", lozenge: "\u25CA", lozf: "\u29EB", lpar: "(", lparlt: "\u2993", lrarr: "\u21C6", lrcorner: "\u231F", lrhar: "\u21CB", lrhard: "\u296D", lrm: "\u200E", lrtri: "\u22BF", lsaquo: "\u2039", Lscr: "\u2112", lscr: "\u{1D4C1}", Lsh: "\u21B0", lsh: "\u21B0", lsim: "\u2272", lsime: "\u2A8D", lsimg: "\u2A8F", lsqb: "[", lsquo: "\u2018", lsquor: "\u201A", Lstrok: "\u0141", lstrok: "\u0142", Lt: "\u226A", LT: "<", lt: "<", ltcc: "\u2AA6", ltcir: "\u2A79", ltdot: "\u22D6", lthree: "\u22CB", ltimes: "\u22C9", ltlarr: "\u2976", ltquest: "\u2A7B", ltri: "\u25C3", ltrie: "\u22B4", ltrif: "\u25C2", ltrPar: "\u2996", lurdshar: "\u294A", luruhar: "\u2966", lvertneqq: "\u2268\uFE00", lvnE: "\u2268\uFE00", macr: "\xAF", male: "\u2642", malt: "\u2720", maltese: "\u2720", Map: "\u2905", map: "\u21A6", mapsto: "\u21A6", mapstodown: "\u21A7", mapstoleft: "\u21A4", mapstoup: "\u21A5", marker: "\u25AE", mcomma: "\u2A29", Mcy: "\u041C", mcy: "\u043C", mdash: "\u2014", mDDot: "\u223A", measuredangle: "\u2221", MediumSpace: "\u205F", Mellintrf: "\u2133", Mfr: "\u{1D510}", mfr: "\u{1D52A}", mho: "\u2127", micro: "\xB5", mid: "\u2223", midast: "*", midcir: "\u2AF0", middot: "\xB7", minus: "\u2212", minusb: "\u229F", minusd: "\u2238", minusdu: "\u2A2A", MinusPlus: "\u2213", mlcp: "\u2ADB", mldr: "\u2026", mnplus: "\u2213", models: "\u22A7", Mopf: "\u{1D544}", mopf: "\u{1D55E}", mp: "\u2213", Mscr: "\u2133", mscr: "\u{1D4C2}", mstpos: "\u223E", Mu: "\u039C", mu: "\u03BC", multimap: "\u22B8", mumap: "\u22B8", nabla: "\u2207", Nacute: "\u0143", nacute: "\u0144", nang: "\u2220\u20D2", nap: "\u2249", napE: "\u2A70\u0338", napid: "\u224B\u0338", napos: "\u0149", napprox: "\u2249", natur: "\u266E", natural: "\u266E", naturals: "\u2115", nbsp: "\xA0", nbump: "\u224E\u0338", nbumpe: "\u224F\u0338", ncap: "\u2A43", Ncaron: "\u0147", ncaron: "\u0148", Ncedil: "\u0145", ncedil: "\u0146", ncong: "\u2247", ncongdot: "\u2A6D\u0338", ncup: "\u2A42", Ncy: "\u041D", ncy: "\u043D", ndash: "\u2013", ne: "\u2260", nearhk: "\u2924", neArr: "\u21D7", nearr: "\u2197", nearrow: "\u2197", nedot: "\u2250\u0338", NegativeMediumSpace: "\u200B", NegativeThickSpace: "\u200B", NegativeThinSpace: "\u200B", NegativeVeryThinSpace: "\u200B", nequiv: "\u2262", nesear: "\u2928", nesim: "\u2242\u0338", NestedGreaterGreater: "\u226B", NestedLessLess: "\u226A", NewLine: "\n", nexist: "\u2204", nexists: "\u2204", Nfr: "\u{1D511}", nfr: "\u{1D52B}", ngE: "\u2267\u0338", nge: "\u2271", ngeq: "\u2271", ngeqq: "\u2267\u0338", ngeqslant: "\u2A7E\u0338", nges: "\u2A7E\u0338", nGg: "\u22D9\u0338", ngsim: "\u2275", nGt: "\u226B\u20D2", ngt: "\u226F", ngtr: "\u226F", nGtv: "\u226B\u0338", nhArr: "\u21CE", nharr: "\u21AE", nhpar: "\u2AF2", ni: "\u220B", nis: "\u22FC", nisd: "\u22FA", niv: "\u220B", NJcy: "\u040A", njcy: "\u045A", nlArr: "\u21CD", nlarr: "\u219A", nldr: "\u2025", nlE: "\u2266\u0338", nle: "\u2270", nLeftarrow: "\u21CD", nleftarrow: "\u219A", nLeftrightarrow: "\u21CE", nleftrightarrow: "\u21AE", nleq: "\u2270", nleqq: "\u2266\u0338", nleqslant: "\u2A7D\u0338", nles: "\u2A7D\u0338", nless: "\u226E", nLl: "\u22D8\u0338", nlsim: "\u2274", nLt: "\u226A\u20D2", nlt: "\u226E", nltri: "\u22EA", nltrie: "\u22EC", nLtv: "\u226A\u0338", nmid: "\u2224", NoBreak: "\u2060", NonBreakingSpace: "\xA0", Nopf: "\u2115", nopf: "\u{1D55F}", Not: "\u2AEC", not: "\xAC", NotCongruent: "\u2262", NotCupCap: "\u226D", NotDoubleVerticalBar: "\u2226", NotElement: "\u2209", NotEqual: "\u2260", NotEqualTilde: "\u2242\u0338", NotExists: "\u2204", NotGreater: "\u226F", NotGreaterEqual: "\u2271", NotGreaterFullEqual: "\u2267\u0338", NotGreaterGreater: "\u226B\u0338", NotGreaterLess: "\u2279", NotGreaterSlantEqual: "\u2A7E\u0338", NotGreaterTilde: "\u2275", NotHumpDownHump: "\u224E\u0338", NotHumpEqual: "\u224F\u0338", notin: "\u2209", notindot: "\u22F5\u0338", notinE: "\u22F9\u0338", notinva: "\u2209", notinvb: "\u22F7", notinvc: "\u22F6", NotLeftTriangle: "\u22EA", NotLeftTriangleBar: "\u29CF\u0338", NotLeftTriangleEqual: "\u22EC", NotLess: "\u226E", NotLessEqual: "\u2270", NotLessGreater: "\u2278", NotLessLess: "\u226A\u0338", NotLessSlantEqual: "\u2A7D\u0338", NotLessTilde: "\u2274", NotNestedGreaterGreater: "\u2AA2\u0338", NotNestedLessLess: "\u2AA1\u0338", notni: "\u220C", notniva: "\u220C", notnivb: "\u22FE", notnivc: "\u22FD", NotPrecedes: "\u2280", NotPrecedesEqual: "\u2AAF\u0338", NotPrecedesSlantEqual: "\u22E0", NotReverseElement: "\u220C", NotRightTriangle: "\u22EB", NotRightTriangleBar: "\u29D0\u0338", NotRightTriangleEqual: "\u22ED", NotSquareSubset: "\u228F\u0338", NotSquareSubsetEqual: "\u22E2", NotSquareSuperset: "\u2290\u0338", NotSquareSupersetEqual: "\u22E3", NotSubset: "\u2282\u20D2", NotSubsetEqual: "\u2288", NotSucceeds: "\u2281", NotSucceedsEqual: "\u2AB0\u0338", NotSucceedsSlantEqual: "\u22E1", NotSucceedsTilde: "\u227F\u0338", NotSuperset: "\u2283\u20D2", NotSupersetEqual: "\u2289", NotTilde: "\u2241", NotTildeEqual: "\u2244", NotTildeFullEqual: "\u2247", NotTildeTilde: "\u2249", NotVerticalBar: "\u2224", npar: "\u2226", nparallel: "\u2226", nparsl: "\u2AFD\u20E5", npart: "\u2202\u0338", npolint: "\u2A14", npr: "\u2280", nprcue: "\u22E0", npre: "\u2AAF\u0338", nprec: "\u2280", npreceq: "\u2AAF\u0338", nrArr: "\u21CF", nrarr: "\u219B", nrarrc: "\u2933\u0338", nrarrw: "\u219D\u0338", nRightarrow: "\u21CF", nrightarrow: "\u219B", nrtri: "\u22EB", nrtrie: "\u22ED", nsc: "\u2281", nsccue: "\u22E1", nsce: "\u2AB0\u0338", Nscr: "\u{1D4A9}", nscr: "\u{1D4C3}", nshortmid: "\u2224", nshortparallel: "\u2226", nsim: "\u2241", nsime: "\u2244", nsimeq: "\u2244", nsmid: "\u2224", nspar: "\u2226", nsqsube: "\u22E2", nsqsupe: "\u22E3", nsub: "\u2284", nsubE: "\u2AC5\u0338", nsube: "\u2288", nsubset: "\u2282\u20D2", nsubseteq: "\u2288", nsubseteqq: "\u2AC5\u0338", nsucc: "\u2281", nsucceq: "\u2AB0\u0338", nsup: "\u2285", nsupE: "\u2AC6\u0338", nsupe: "\u2289", nsupset: "\u2283\u20D2", nsupseteq: "\u2289", nsupseteqq: "\u2AC6\u0338", ntgl: "\u2279", Ntilde: "\xD1", ntilde: "\xF1", ntlg: "\u2278", ntriangleleft: "\u22EA", ntrianglelefteq: "\u22EC", ntriangleright: "\u22EB", ntrianglerighteq: "\u22ED", Nu: "\u039D", nu: "\u03BD", num: "#", numero: "\u2116", numsp: "\u2007", nvap: "\u224D\u20D2", nVDash: "\u22AF", nVdash: "\u22AE", nvDash: "\u22AD", nvdash: "\u22AC", nvge: "\u2265\u20D2", nvgt: ">\u20D2", nvHarr: "\u2904", nvinfin: "\u29DE", nvlArr: "\u2902", nvle: "\u2264\u20D2", nvlt: "<\u20D2", nvltrie: "\u22B4\u20D2", nvrArr: "\u2903", nvrtrie: "\u22B5\u20D2", nvsim: "\u223C\u20D2", nwarhk: "\u2923", nwArr: "\u21D6", nwarr: "\u2196", nwarrow: "\u2196", nwnear: "\u2927", Oacute: "\xD3", oacute: "\xF3", oast: "\u229B", ocir: "\u229A", Ocirc: "\xD4", ocirc: "\xF4", Ocy: "\u041E", ocy: "\u043E", odash: "\u229D", Odblac: "\u0150", odblac: "\u0151", odiv: "\u2A38", odot: "\u2299", odsold: "\u29BC", OElig: "\u0152", oelig: "\u0153", ofcir: "\u29BF", Ofr: "\u{1D512}", ofr: "\u{1D52C}", ogon: "\u02DB", Ograve: "\xD2", ograve: "\xF2", ogt: "\u29C1", ohbar: "\u29B5", ohm: "\u03A9", oint: "\u222E", olarr: "\u21BA", olcir: "\u29BE", olcross: "\u29BB", oline: "\u203E", olt: "\u29C0", Omacr: "\u014C", omacr: "\u014D", Omega: "\u03A9", omega: "\u03C9", Omicron: "\u039F", omicron: "\u03BF", omid: "\u29B6", ominus: "\u2296", Oopf: "\u{1D546}", oopf: "\u{1D560}", opar: "\u29B7", OpenCurlyDoubleQuote: "\u201C", OpenCurlyQuote: "\u2018", operp: "\u29B9", oplus: "\u2295", Or: "\u2A54", or: "\u2228", orarr: "\u21BB", ord: "\u2A5D", order: "\u2134", orderof: "\u2134", ordf: "\xAA", ordm: "\xBA", origof: "\u22B6", oror: "\u2A56", orslope: "\u2A57", orv: "\u2A5B", oS: "\u24C8", Oscr: "\u{1D4AA}", oscr: "\u2134", Oslash: "\xD8", oslash: "\xF8", osol: "\u2298", Otilde: "\xD5", otilde: "\xF5", Otimes: "\u2A37", otimes: "\u2297", otimesas: "\u2A36", Ouml: "\xD6", ouml: "\xF6", ovbar: "\u233D", OverBar: "\u203E", OverBrace: "\u23DE", OverBracket: "\u23B4", OverParenthesis: "\u23DC", par: "\u2225", para: "\xB6", parallel: "\u2225", parsim: "\u2AF3", parsl: "\u2AFD", part: "\u2202", PartialD: "\u2202", Pcy: "\u041F", pcy: "\u043F", percnt: "%", period: ".", permil: "\u2030", perp: "\u22A5", pertenk: "\u2031", Pfr: "\u{1D513}", pfr: "\u{1D52D}", Phi: "\u03A6", phi: "\u03C6", phiv: "\u03D5", phmmat: "\u2133", phone: "\u260E", Pi: "\u03A0", pi: "\u03C0", pitchfork: "\u22D4", piv: "\u03D6", planck: "\u210F", planckh: "\u210E", plankv: "\u210F", plus: "+", plusacir: "\u2A23", plusb: "\u229E", pluscir: "\u2A22", plusdo: "\u2214", plusdu: "\u2A25", pluse: "\u2A72", PlusMinus: "\xB1", plusmn: "\xB1", plussim: "\u2A26", plustwo: "\u2A27", pm: "\xB1", Poincareplane: "\u210C", pointint: "\u2A15", Popf: "\u2119", popf: "\u{1D561}", pound: "\xA3", Pr: "\u2ABB", pr: "\u227A", prap: "\u2AB7", prcue: "\u227C", prE: "\u2AB3", pre: "\u2AAF", prec: "\u227A", precapprox: "\u2AB7", preccurlyeq: "\u227C", Precedes: "\u227A", PrecedesEqual: "\u2AAF", PrecedesSlantEqual: "\u227C", PrecedesTilde: "\u227E", preceq: "\u2AAF", precnapprox: "\u2AB9", precneqq: "\u2AB5", precnsim: "\u22E8", precsim: "\u227E", Prime: "\u2033", prime: "\u2032", primes: "\u2119", prnap: "\u2AB9", prnE: "\u2AB5", prnsim: "\u22E8", prod: "\u220F", Product: "\u220F", profalar: "\u232E", profline: "\u2312", profsurf: "\u2313", prop: "\u221D", Proportion: "\u2237", Proportional: "\u221D", propto: "\u221D", prsim: "\u227E", prurel: "\u22B0", Pscr: "\u{1D4AB}", pscr: "\u{1D4C5}", Psi: "\u03A8", psi: "\u03C8", puncsp: "\u2008", Qfr: "\u{1D514}", qfr: "\u{1D52E}", qint: "\u2A0C", Qopf: "\u211A", qopf: "\u{1D562}", qprime: "\u2057", Qscr: "\u{1D4AC}", qscr: "\u{1D4C6}", quaternions: "\u210D", quatint: "\u2A16", quest: "?", questeq: "\u225F", QUOT: '"', quot: '"', rAarr: "\u21DB", race: "\u223D\u0331", Racute: "\u0154", racute: "\u0155", radic: "\u221A", raemptyv: "\u29B3", Rang: "\u27EB", rang: "\u27E9", rangd: "\u2992", range: "\u29A5", rangle: "\u27E9", raquo: "\xBB", Rarr: "\u21A0", rArr: "\u21D2", rarr: "\u2192", rarrap: "\u2975", rarrb: "\u21E5", rarrbfs: "\u2920", rarrc: "\u2933", rarrfs: "\u291E", rarrhk: "\u21AA", rarrlp: "\u21AC", rarrpl: "\u2945", rarrsim: "\u2974", Rarrtl: "\u2916", rarrtl: "\u21A3", rarrw: "\u219D", rAtail: "\u291C", ratail: "\u291A", ratio: "\u2236", rationals: "\u211A", RBarr: "\u2910", rBarr: "\u290F", rbarr: "\u290D", rbbrk: "\u2773", rbrace: "}", rbrack: "]", rbrke: "\u298C", rbrksld: "\u298E", rbrkslu: "\u2990", Rcaron: "\u0158", rcaron: "\u0159", Rcedil: "\u0156", rcedil: "\u0157", rceil: "\u2309", rcub: "}", Rcy: "\u0420", rcy: "\u0440", rdca: "\u2937", rdldhar: "\u2969", rdquo: "\u201D", rdquor: "\u201D", rdsh: "\u21B3", Re: "\u211C", real: "\u211C", realine: "\u211B", realpart: "\u211C", reals: "\u211D", rect: "\u25AD", REG: "\xAE", reg: "\xAE", ReverseElement: "\u220B", ReverseEquilibrium: "\u21CB", ReverseUpEquilibrium: "\u296F", rfisht: "\u297D", rfloor: "\u230B", Rfr: "\u211C", rfr: "\u{1D52F}", rHar: "\u2964", rhard: "\u21C1", rharu: "\u21C0", rharul: "\u296C", Rho: "\u03A1", rho: "\u03C1", rhov: "\u03F1", RightAngleBracket: "\u27E9", RightArrow: "\u2192", Rightarrow: "\u21D2", rightarrow: "\u2192", RightArrowBar: "\u21E5", RightArrowLeftArrow: "\u21C4", rightarrowtail: "\u21A3", RightCeiling: "\u2309", RightDoubleBracket: "\u27E7", RightDownTeeVector: "\u295D", RightDownVector: "\u21C2", RightDownVectorBar: "\u2955", RightFloor: "\u230B", rightharpoondown: "\u21C1", rightharpoonup: "\u21C0", rightleftarrows: "\u21C4", rightleftharpoons: "\u21CC", rightrightarrows: "\u21C9", rightsquigarrow: "\u219D", RightTee: "\u22A2", RightTeeArrow: "\u21A6", RightTeeVector: "\u295B", rightthreetimes: "\u22CC", RightTriangle: "\u22B3", RightTriangleBar: "\u29D0", RightTriangleEqual: "\u22B5", RightUpDownVector: "\u294F", RightUpTeeVector: "\u295C", RightUpVector: "\u21BE", RightUpVectorBar: "\u2954", RightVector: "\u21C0", RightVectorBar: "\u2953", ring: "\u02DA", risingdotseq: "\u2253", rlarr: "\u21C4", rlhar: "\u21CC", rlm: "\u200F", rmoust: "\u23B1", rmoustache: "\u23B1", rnmid: "\u2AEE", roang: "\u27ED", roarr: "\u21FE", robrk: "\u27E7", ropar: "\u2986", Ropf: "\u211D", ropf: "\u{1D563}", roplus: "\u2A2E", rotimes: "\u2A35", RoundImplies: "\u2970", rpar: ")", rpargt: "\u2994", rppolint: "\u2A12", rrarr: "\u21C9", Rrightarrow: "\u21DB", rsaquo: "\u203A", Rscr: "\u211B", rscr: "\u{1D4C7}", Rsh: "\u21B1", rsh: "\u21B1", rsqb: "]", rsquo: "\u2019", rsquor: "\u2019", rthree: "\u22CC", rtimes: "\u22CA", rtri: "\u25B9", rtrie: "\u22B5", rtrif: "\u25B8", rtriltri: "\u29CE", RuleDelayed: "\u29F4", ruluhar: "\u2968", rx: "\u211E", Sacute: "\u015A", sacute: "\u015B", sbquo: "\u201A", Sc: "\u2ABC", sc: "\u227B", scap: "\u2AB8", Scaron: "\u0160", scaron: "\u0161", sccue: "\u227D", scE: "\u2AB4", sce: "\u2AB0", Scedil: "\u015E", scedil: "\u015F", Scirc: "\u015C", scirc: "\u015D", scnap: "\u2ABA", scnE: "\u2AB6", scnsim: "\u22E9", scpolint: "\u2A13", scsim: "\u227F", Scy: "\u0421", scy: "\u0441", sdot: "\u22C5", sdotb: "\u22A1", sdote: "\u2A66", searhk: "\u2925", seArr: "\u21D8", searr: "\u2198", searrow: "\u2198", sect: "\xA7", semi: ";", seswar: "\u2929", setminus: "\u2216", setmn: "\u2216", sext: "\u2736", Sfr: "\u{1D516}", sfr: "\u{1D530}", sfrown: "\u2322", sharp: "\u266F", SHCHcy: "\u0429", shchcy: "\u0449", SHcy: "\u0428", shcy: "\u0448", ShortDownArrow: "\u2193", ShortLeftArrow: "\u2190", shortmid: "\u2223", shortparallel: "\u2225", ShortRightArrow: "\u2192", ShortUpArrow: "\u2191", shy: "\xAD", Sigma: "\u03A3", sigma: "\u03C3", sigmaf: "\u03C2", sigmav: "\u03C2", sim: "\u223C", simdot: "\u2A6A", sime: "\u2243", simeq: "\u2243", simg: "\u2A9E", simgE: "\u2AA0", siml: "\u2A9D", simlE: "\u2A9F", simne: "\u2246", simplus: "\u2A24", simrarr: "\u2972", slarr: "\u2190", SmallCircle: "\u2218", smallsetminus: "\u2216", smashp: "\u2A33", smeparsl: "\u29E4", smid: "\u2223", smile: "\u2323", smt: "\u2AAA", smte: "\u2AAC", smtes: "\u2AAC\uFE00", SOFTcy: "\u042C", softcy: "\u044C", sol: "/", solb: "\u29C4", solbar: "\u233F", Sopf: "\u{1D54A}", sopf: "\u{1D564}", spades: "\u2660", spadesuit: "\u2660", spar: "\u2225", sqcap: "\u2293", sqcaps: "\u2293\uFE00", sqcup: "\u2294", sqcups: "\u2294\uFE00", Sqrt: "\u221A", sqsub: "\u228F", sqsube: "\u2291", sqsubset: "\u228F", sqsubseteq: "\u2291", sqsup: "\u2290", sqsupe: "\u2292", sqsupset: "\u2290", sqsupseteq: "\u2292", squ: "\u25A1", Square: "\u25A1", square: "\u25A1", SquareIntersection: "\u2293", SquareSubset: "\u228F", SquareSubsetEqual: "\u2291", SquareSuperset: "\u2290", SquareSupersetEqual: "\u2292", SquareUnion: "\u2294", squarf: "\u25AA", squf: "\u25AA", srarr: "\u2192", Sscr: "\u{1D4AE}", sscr: "\u{1D4C8}", ssetmn: "\u2216", ssmile: "\u2323", sstarf: "\u22C6", Star: "\u22C6", star: "\u2606", starf: "\u2605", straightepsilon: "\u03F5", straightphi: "\u03D5", strns: "\xAF", Sub: "\u22D0", sub: "\u2282", subdot: "\u2ABD", subE: "\u2AC5", sube: "\u2286", subedot: "\u2AC3", submult: "\u2AC1", subnE: "\u2ACB", subne: "\u228A", subplus: "\u2ABF", subrarr: "\u2979", Subset: "\u22D0", subset: "\u2282", subseteq: "\u2286", subseteqq: "\u2AC5", SubsetEqual: "\u2286", subsetneq: "\u228A", subsetneqq: "\u2ACB", subsim: "\u2AC7", subsub: "\u2AD5", subsup: "\u2AD3", succ: "\u227B", succapprox: "\u2AB8", succcurlyeq: "\u227D", Succeeds: "\u227B", SucceedsEqual: "\u2AB0", SucceedsSlantEqual: "\u227D", SucceedsTilde: "\u227F", succeq: "\u2AB0", succnapprox: "\u2ABA", succneqq: "\u2AB6", succnsim: "\u22E9", succsim: "\u227F", SuchThat: "\u220B", Sum: "\u2211", sum: "\u2211", sung: "\u266A", Sup: "\u22D1", sup: "\u2283", sup1: "\xB9", sup2: "\xB2", sup3: "\xB3", supdot: "\u2ABE", supdsub: "\u2AD8", supE: "\u2AC6", supe: "\u2287", supedot: "\u2AC4", Superset: "\u2283", SupersetEqual: "\u2287", suphsol: "\u27C9", suphsub: "\u2AD7", suplarr: "\u297B", supmult: "\u2AC2", supnE: "\u2ACC", supne: "\u228B", supplus: "\u2AC0", Supset: "\u22D1", supset: "\u2283", supseteq: "\u2287", supseteqq: "\u2AC6", supsetneq: "\u228B", supsetneqq: "\u2ACC", supsim: "\u2AC8", supsub: "\u2AD4", supsup: "\u2AD6", swarhk: "\u2926", swArr: "\u21D9", swarr: "\u2199", swarrow: "\u2199", swnwar: "\u292A", szlig: "\xDF", Tab: "	", target: "\u2316", Tau: "\u03A4", tau: "\u03C4", tbrk: "\u23B4", Tcaron: "\u0164", tcaron: "\u0165", Tcedil: "\u0162", tcedil: "\u0163", Tcy: "\u0422", tcy: "\u0442", tdot: "\u20DB", telrec: "\u2315", Tfr: "\u{1D517}", tfr: "\u{1D531}", there4: "\u2234", Therefore: "\u2234", therefore: "\u2234", Theta: "\u0398", theta: "\u03B8", thetasym: "\u03D1", thetav: "\u03D1", thickapprox: "\u2248", thicksim: "\u223C", ThickSpace: "\u205F\u200A", thinsp: "\u2009", ThinSpace: "\u2009", thkap: "\u2248", thksim: "\u223C", THORN: "\xDE", thorn: "\xFE", Tilde: "\u223C", tilde: "\u02DC", TildeEqual: "\u2243", TildeFullEqual: "\u2245", TildeTilde: "\u2248", times: "\xD7", timesb: "\u22A0", timesbar: "\u2A31", timesd: "\u2A30", tint: "\u222D", toea: "\u2928", top: "\u22A4", topbot: "\u2336", topcir: "\u2AF1", Topf: "\u{1D54B}", topf: "\u{1D565}", topfork: "\u2ADA", tosa: "\u2929", tprime: "\u2034", TRADE: "\u2122", trade: "\u2122", triangle: "\u25B5", triangledown: "\u25BF", triangleleft: "\u25C3", trianglelefteq: "\u22B4", triangleq: "\u225C", triangleright: "\u25B9", trianglerighteq: "\u22B5", tridot: "\u25EC", trie: "\u225C", triminus: "\u2A3A", TripleDot: "\u20DB", triplus: "\u2A39", trisb: "\u29CD", tritime: "\u2A3B", trpezium: "\u23E2", Tscr: "\u{1D4AF}", tscr: "\u{1D4C9}", TScy: "\u0426", tscy: "\u0446", TSHcy: "\u040B", tshcy: "\u045B", Tstrok: "\u0166", tstrok: "\u0167", twixt: "\u226C", twoheadleftarrow: "\u219E", twoheadrightarrow: "\u21A0", Uacute: "\xDA", uacute: "\xFA", Uarr: "\u219F", uArr: "\u21D1", uarr: "\u2191", Uarrocir: "\u2949", Ubrcy: "\u040E", ubrcy: "\u045E", Ubreve: "\u016C", ubreve: "\u016D", Ucirc: "\xDB", ucirc: "\xFB", Ucy: "\u0423", ucy: "\u0443", udarr: "\u21C5", Udblac: "\u0170", udblac: "\u0171", udhar: "\u296E", ufisht: "\u297E", Ufr: "\u{1D518}", ufr: "\u{1D532}", Ugrave: "\xD9", ugrave: "\xF9", uHar: "\u2963", uharl: "\u21BF", uharr: "\u21BE", uhblk: "\u2580", ulcorn: "\u231C", ulcorner: "\u231C", ulcrop: "\u230F", ultri: "\u25F8", Umacr: "\u016A", umacr: "\u016B", uml: "\xA8", UnderBar: "_", UnderBrace: "\u23DF", UnderBracket: "\u23B5", UnderParenthesis: "\u23DD", Union: "\u22C3", UnionPlus: "\u228E", Uogon: "\u0172", uogon: "\u0173", Uopf: "\u{1D54C}", uopf: "\u{1D566}", UpArrow: "\u2191", Uparrow: "\u21D1", uparrow: "\u2191", UpArrowBar: "\u2912", UpArrowDownArrow: "\u21C5", UpDownArrow: "\u2195", Updownarrow: "\u21D5", updownarrow: "\u2195", UpEquilibrium: "\u296E", upharpoonleft: "\u21BF", upharpoonright: "\u21BE", uplus: "\u228E", UpperLeftArrow: "\u2196", UpperRightArrow: "\u2197", Upsi: "\u03D2", upsi: "\u03C5", upsih: "\u03D2", Upsilon: "\u03A5", upsilon: "\u03C5", UpTee: "\u22A5", UpTeeArrow: "\u21A5", upuparrows: "\u21C8", urcorn: "\u231D", urcorner: "\u231D", urcrop: "\u230E", Uring: "\u016E", uring: "\u016F", urtri: "\u25F9", Uscr: "\u{1D4B0}", uscr: "\u{1D4CA}", utdot: "\u22F0", Utilde: "\u0168", utilde: "\u0169", utri: "\u25B5", utrif: "\u25B4", uuarr: "\u21C8", Uuml: "\xDC", uuml: "\xFC", uwangle: "\u29A7", vangrt: "\u299C", varepsilon: "\u03F5", varkappa: "\u03F0", varnothing: "\u2205", varphi: "\u03D5", varpi: "\u03D6", varpropto: "\u221D", vArr: "\u21D5", varr: "\u2195", varrho: "\u03F1", varsigma: "\u03C2", varsubsetneq: "\u228A\uFE00", varsubsetneqq: "\u2ACB\uFE00", varsupsetneq: "\u228B\uFE00", varsupsetneqq: "\u2ACC\uFE00", vartheta: "\u03D1", vartriangleleft: "\u22B2", vartriangleright: "\u22B3", Vbar: "\u2AEB", vBar: "\u2AE8", vBarv: "\u2AE9", Vcy: "\u0412", vcy: "\u0432", VDash: "\u22AB", Vdash: "\u22A9", vDash: "\u22A8", vdash: "\u22A2", Vdashl: "\u2AE6", Vee: "\u22C1", vee: "\u2228", veebar: "\u22BB", veeeq: "\u225A", vellip: "\u22EE", Verbar: "\u2016", verbar: "|", Vert: "\u2016", vert: "|", VerticalBar: "\u2223", VerticalLine: "|", VerticalSeparator: "\u2758", VerticalTilde: "\u2240", VeryThinSpace: "\u200A", Vfr: "\u{1D519}", vfr: "\u{1D533}", vltri: "\u22B2", vnsub: "\u2282\u20D2", vnsup: "\u2283\u20D2", Vopf: "\u{1D54D}", vopf: "\u{1D567}", vprop: "\u221D", vrtri: "\u22B3", Vscr: "\u{1D4B1}", vscr: "\u{1D4CB}", vsubnE: "\u2ACB\uFE00", vsubne: "\u228A\uFE00", vsupnE: "\u2ACC\uFE00", vsupne: "\u228B\uFE00", Vvdash: "\u22AA", vzigzag: "\u299A", Wcirc: "\u0174", wcirc: "\u0175", wedbar: "\u2A5F", Wedge: "\u22C0", wedge: "\u2227", wedgeq: "\u2259", weierp: "\u2118", Wfr: "\u{1D51A}", wfr: "\u{1D534}", Wopf: "\u{1D54E}", wopf: "\u{1D568}", wp: "\u2118", wr: "\u2240", wreath: "\u2240", Wscr: "\u{1D4B2}", wscr: "\u{1D4CC}", xcap: "\u22C2", xcirc: "\u25EF", xcup: "\u22C3", xdtri: "\u25BD", Xfr: "\u{1D51B}", xfr: "\u{1D535}", xhArr: "\u27FA", xharr: "\u27F7", Xi: "\u039E", xi: "\u03BE", xlArr: "\u27F8", xlarr: "\u27F5", xmap: "\u27FC", xnis: "\u22FB", xodot: "\u2A00", Xopf: "\u{1D54F}", xopf: "\u{1D569}", xoplus: "\u2A01", xotime: "\u2A02", xrArr: "\u27F9", xrarr: "\u27F6", Xscr: "\u{1D4B3}", xscr: "\u{1D4CD}", xsqcup: "\u2A06", xuplus: "\u2A04", xutri: "\u25B3", xvee: "\u22C1", xwedge: "\u22C0", Yacute: "\xDD", yacute: "\xFD", YAcy: "\u042F", yacy: "\u044F", Ycirc: "\u0176", ycirc: "\u0177", Ycy: "\u042B", ycy: "\u044B", yen: "\xA5", Yfr: "\u{1D51C}", yfr: "\u{1D536}", YIcy: "\u0407", yicy: "\u0457", Yopf: "\u{1D550}", yopf: "\u{1D56A}", Yscr: "\u{1D4B4}", yscr: "\u{1D4CE}", YUcy: "\u042E", yucy: "\u044E", Yuml: "\u0178", yuml: "\xFF", Zacute: "\u0179", zacute: "\u017A", Zcaron: "\u017D", zcaron: "\u017E", Zcy: "\u0417", zcy: "\u0437", Zdot: "\u017B", zdot: "\u017C", zeetrf: "\u2128", ZeroWidthSpace: "\u200B", Zeta: "\u0396", zeta: "\u03B6", Zfr: "\u2128", zfr: "\u{1D537}", ZHcy: "\u0416", zhcy: "\u0436", zigrarr: "\u21DD", Zopf: "\u2124", zopf: "\u{1D56B}", Zscr: "\u{1D4B5}", zscr: "\u{1D4CF}", zwj: "\u200D", zwnj: "\u200C" }), e2.entityMap = e2.HTML_ENTITIES;
    })(fe)), fe;
  }
  var ge, we, Ee, be = {};
  function ve() {
    if (ge) return be;
    ge = 1;
    var e2 = ne(), t2 = he(), r2 = ie(), n2 = e2.isHTMLEscapableRawTextElement, a2 = e2.isHTMLMimeType, o2 = e2.isHTMLRawTextElement, i2 = e2.hasOwn, s2 = e2.NAMESPACE, l2 = r2.ParseError, c2 = r2.DOMException;
    function u2() {
    }
    u2.prototype = { parse: function(r3, n3, o3) {
      var s3 = this.domBuilder;
      s3.startDocument(), x2(n3, n3 = /* @__PURE__ */ Object.create(null)), (function(r4, n4, o4, s4, u3) {
        var x3 = a2(s4.mimeType);
        r4.indexOf(t2.UNICODE_REPLACEMENT_CHARACTER) >= 0 && u3.warning("Unicode replacement character detected, source encoding issues?");
        function g3(e3) {
          if (e3 > 65535) {
            var t3 = 55296 + ((e3 -= 65536) >> 10), r5 = 56320 + (1023 & e3);
            return String.fromCharCode(t3, r5);
          }
          return String.fromCharCode(e3);
        }
        function v2(e3) {
          var r5 = ";" === e3[e3.length - 1] ? e3 : e3 + ";";
          if (!x3 && r5 !== e3) return u3.error("EntityRef: expecting ;"), e3;
          var n5 = t2.Reference.exec(r5);
          if (!n5 || n5[0].length !== r5.length) return u3.error("entity not matching Reference production: " + e3), e3;
          var a3 = r5.slice(1, -1);
          return i2(o4, a3) ? o4[a3] : "#" === a3.charAt(0) ? g3(parseInt(a3.substring(1).replace("x", "0x"))) : (u3.error("entity not found:" + e3), e3);
        }
        function A2(e3) {
          if (e3 > S2) {
            var t3 = r4.substring(S2, e3).replace(h2, v2);
            _2 && D2(S2), s4.characters(t3, 0, e3 - S2), S2 = e3;
          }
        }
        var C2 = 0, T2 = 0, N2 = /\r\n?|\n|$/g, _2 = s4.locator;
        function D2(e3, t3) {
          for (; e3 >= T2 && (t3 = N2.exec(r4)); ) C2 = T2, T2 = t3.index + t3[0].length, _2.lineNumber++;
          _2.columnNumber = e3 - C2 + 1;
        }
        var y2 = [{ currentNSMap: n4 }], q2 = [], S2 = 0;
        for (; ; ) {
          try {
            var I2 = r4.indexOf("<", S2);
            if (I2 < 0) {
              if (!x3 && q2.length > 0) return u3.fatalError("unclosed xml tag(s): " + q2.join(", "));
              if (!r4.substring(S2).match(/^\s*$/)) {
                var O2 = s4.doc, L2 = O2.createTextNode(r4.substring(S2));
                if (O2.documentElement) return u3.error("Extra content at the end of the document");
                O2.appendChild(L2), s4.currentElement = L2;
              }
              return;
            }
            if (I2 > S2) {
              var R2 = r4.substring(S2, I2);
              x3 || 0 !== q2.length || (R2 = R2.replace(new RegExp(t2.S_OPT.source, "g"), "")) && u3.error("Unexpected content outside root element: '" + R2 + "'"), A2(I2);
            }
            switch (r4.charAt(I2 + 1)) {
              case "/":
                var M2 = r4.indexOf(">", I2 + 2), B2 = r4.substring(I2 + 2, M2 > 0 ? M2 : void 0);
                if (!B2) return u3.fatalError("end tag name missing");
                var F2 = M2 > 0 && t2.reg("^", t2.QName_group, t2.S_OPT, "$").exec(B2);
                if (!F2) return u3.fatalError('end tag name contains invalid characters: "' + B2 + '"');
                if (!s4.currentElement && !s4.doc.documentElement) return;
                var k2 = q2[q2.length - 1] || s4.currentElement.tagName || s4.doc.documentElement.tagName || "";
                if (k2 !== F2[1]) {
                  var U2 = F2[1].toLowerCase();
                  if (!x3 || k2.toLowerCase() !== U2) return u3.fatalError('Opening and ending tag mismatch: "' + k2 + '" != "' + B2 + '"');
                }
                var P2 = y2.pop();
                q2.pop();
                var H2 = P2.localNSMap;
                if (s4.endElement(P2.uri, P2.localName, k2), H2) for (var V2 in H2) i2(H2, V2) && s4.endPrefixMapping(V2);
                M2++;
                break;
              case "?":
                _2 && D2(I2), M2 = E2(r4, I2, s4, u3);
                break;
              case "!":
                _2 && D2(I2), M2 = w2(r4, I2, s4, u3, x3);
                break;
              default:
                _2 && D2(I2);
                var $2 = new b2(), G2 = y2[y2.length - 1].currentNSMap, Y2 = (M2 = m2(r4, I2, $2, G2, v2, u3, x3), $2.length);
                if ($2.closed || (x3 && e2.isHTMLVoidElement($2.tagName) ? $2.closed = true : q2.push($2.tagName)), _2 && Y2) {
                  for (var X2 = d2(_2, {}), j2 = 0; j2 < Y2; j2++) {
                    var z2 = $2[j2];
                    D2(z2.offset), z2.locator = d2(_2, {});
                  }
                  s4.locator = X2, p2($2, s4, G2) && y2.push($2), s4.locator = _2;
                } else p2($2, s4, G2) && y2.push($2);
                x3 && !$2.closed ? M2 = f2(r4, M2, $2.tagName, v2, s4) : M2++;
            }
          } catch (e3) {
            if (e3 instanceof l2) throw e3;
            if (e3 instanceof c2) throw new l2(e3.name + ": " + e3.message, s4.locator, e3);
            u3.error("element parse error: " + e3), M2 = -1;
          }
          M2 > S2 ? S2 = M2 : A2(Math.max(I2, S2) + 1);
        }
      })(r3, n3, o3, s3, this.errorHandler), s3.endDocument();
    } };
    var h2 = /&#?\w+;?/g;
    function d2(e3, t3) {
      return t3.lineNumber = e3.lineNumber, t3.columnNumber = e3.columnNumber, t3;
    }
    function m2(e3, t3, r3, n3, a3, o3, s3) {
      function l3(e4, t4, n4) {
        return i2(r3.attributeNames, e4) ? o3.fatalError("Attribute " + e4 + " redefined") : !s3 && t4.indexOf("<") >= 0 ? o3.fatalError("Unescaped '<' not allowed in attributes values") : void r3.addValue(e4, t4.replace(/[\t\n\r]/g, " ").replace(h2, a3), n4);
      }
      for (var c3, u3 = ++t3, d3 = 0; ; ) {
        var m3 = e3.charAt(u3);
        switch (m3) {
          case "=":
            if (1 === d3) c3 = e3.slice(t3, u3), d3 = 3;
            else {
              if (2 !== d3) throw new Error("attribute equal must after attrName");
              d3 = 3;
            }
            break;
          case "'":
          case '"':
            if (3 === d3 || 1 === d3) {
              if (1 === d3 && (o3.warning('attribute value must after "="'), c3 = e3.slice(t3, u3)), t3 = u3 + 1, !((u3 = e3.indexOf(m3, t3)) > 0)) throw new Error("attribute value no end '" + m3 + "' match");
              l3(c3, p3 = e3.slice(t3, u3), t3 - 1), d3 = 5;
            } else {
              if (4 != d3) throw new Error('attribute value must after "="');
              l3(c3, p3 = e3.slice(t3, u3), t3), o3.warning('attribute "' + c3 + '" missed start quot(' + m3 + ")!!"), t3 = u3 + 1, d3 = 5;
            }
            break;
          case "/":
            switch (d3) {
              case 0:
                r3.setTagName(e3.slice(t3, u3));
              case 5:
              case 6:
              case 7:
                d3 = 7, r3.closed = true;
              case 4:
              case 1:
                break;
              case 2:
                r3.closed = true;
                break;
              default:
                throw new Error("attribute invalid close char('/')");
            }
            break;
          case "":
            return o3.error("unexpected end of input"), 0 == d3 && r3.setTagName(e3.slice(t3, u3)), u3;
          case ">":
            switch (d3) {
              case 0:
                r3.setTagName(e3.slice(t3, u3));
              case 5:
              case 6:
              case 7:
                break;
              case 4:
              case 1:
                "/" === (p3 = e3.slice(t3, u3)).slice(-1) && (r3.closed = true, p3 = p3.slice(0, -1));
              case 2:
                2 === d3 && (p3 = c3), 4 == d3 ? (o3.warning('attribute "' + p3 + '" missed quot(")!'), l3(c3, p3, t3)) : (s3 || o3.warning('attribute "' + p3 + '" missed value!! "' + p3 + '" instead!!'), l3(p3, p3, t3));
                break;
              case 3:
                if (!s3) return o3.fatalError(`AttValue: ' or " expected`);
            }
            return u3;
          case "\x80":
            m3 = " ";
          default:
            if (m3 <= " ") switch (d3) {
              case 0:
                r3.setTagName(e3.slice(t3, u3)), d3 = 6;
                break;
              case 1:
                c3 = e3.slice(t3, u3), d3 = 2;
                break;
              case 4:
                var p3 = e3.slice(t3, u3);
                o3.warning('attribute "' + p3 + '" missed quot(")!!'), l3(c3, p3, t3);
              case 5:
                d3 = 6;
            }
            else switch (d3) {
              case 2:
                s3 || o3.warning('attribute "' + c3 + '" missed value!! "' + c3 + '" instead2!!'), l3(c3, c3, t3), t3 = u3, d3 = 1;
                break;
              case 5:
                o3.warning('attribute space is required"' + c3 + '"!!');
              case 6:
                d3 = 1, t3 = u3;
                break;
              case 3:
                d3 = 4, t3 = u3;
                break;
              case 7:
                throw new Error("elements closed character '/' and '>' must be connected to");
            }
        }
        u3++;
      }
    }
    function p2(e3, t3, r3) {
      for (var n3 = e3.tagName, a3 = null, o3 = e3.length; o3--; ) {
        var l3 = e3[o3], c3 = l3.qName, u3 = l3.value;
        if ((p3 = c3.indexOf(":")) > 0) var h3 = l3.prefix = c3.slice(0, p3), d3 = c3.slice(p3 + 1), m3 = "xmlns" === h3 && d3;
        else d3 = c3, h3 = null, m3 = "xmlns" === c3 && "";
        l3.localName = d3, false !== m3 && (null == a3 && (a3 = /* @__PURE__ */ Object.create(null), x2(r3, r3 = /* @__PURE__ */ Object.create(null))), r3[m3] = a3[m3] = u3, l3.uri = s2.XMLNS, t3.startPrefixMapping(m3, u3));
      }
      for (o3 = e3.length; o3--; ) (l3 = e3[o3]).prefix && ("xml" === l3.prefix && (l3.uri = s2.XML), "xmlns" !== l3.prefix && (l3.uri = r3[l3.prefix]));
      var p3;
      (p3 = n3.indexOf(":")) > 0 ? (h3 = e3.prefix = n3.slice(0, p3), d3 = e3.localName = n3.slice(p3 + 1)) : (h3 = null, d3 = e3.localName = n3);
      var f3 = e3.uri = r3[h3 || ""];
      if (t3.startElement(f3, d3, n3, e3), !e3.closed) return e3.currentNSMap = r3, e3.localNSMap = a3, true;
      if (t3.endElement(f3, d3, n3), a3) for (h3 in a3) i2(a3, h3) && t3.endPrefixMapping(h3);
    }
    function f2(e3, t3, r3, a3, i3) {
      var s3 = n2(r3);
      if (s3 || o2(r3)) {
        var l3 = e3.indexOf("</" + r3 + ">", t3), c3 = e3.substring(t3 + 1, l3);
        return s3 && (c3 = c3.replace(h2, a3)), i3.characters(c3, 0, c3.length), l3;
      }
      return t3 + 1;
    }
    function x2(e3, t3) {
      for (var r3 in e3) i2(e3, r3) && (t3[r3] = e3[r3]);
    }
    function g2(e3, r3) {
      var n3 = r3;
      function a3(t3) {
        return t3 = t3 || 0, e3.charAt(n3 + t3);
      }
      function o3(e4) {
        n3 += e4 = e4 || 1;
      }
      function i3() {
        return e3.substring(n3);
      }
      return { char: a3, getIndex: function() {
        return n3;
      }, getMatch: function(e4) {
        var r4 = t2.reg("^", e4).exec(i3());
        return r4 ? (o3(r4[0].length), r4[0]) : null;
      }, getSource: function() {
        return e3;
      }, skip: o3, skipBlanks: function() {
        for (var t3 = 0; n3 < e3.length; ) {
          var r4 = a3();
          if (" " !== r4 && "\n" !== r4 && "	" !== r4 && "\r" !== r4) return t3;
          t3++, o3();
        }
        return -1;
      }, substringFromIndex: i3, substringStartsWith: function(t3) {
        return e3.substring(n3, n3 + t3.length) === t3;
      }, substringStartsWithCaseInsensitive: function(t3) {
        return e3.substring(n3, n3 + t3.length).toUpperCase() === t3.toUpperCase();
      } };
    }
    function w2(e3, r3, n3, a3, o3) {
      var i3 = g2(e3, r3);
      switch (o3 ? i3.char(2).toUpperCase() : i3.char(2)) {
        case "-":
          var s3 = i3.getMatch(t2.Comment);
          return s3 ? (n3.comment(s3, t2.COMMENT_START.length, s3.length - t2.COMMENT_START.length - t2.COMMENT_END.length), i3.getIndex()) : a3.fatalError("comment is not well-formed at position " + i3.getIndex());
        case "[":
          var l3 = i3.getMatch(t2.CDSect);
          return l3 ? o3 || n3.currentElement ? (n3.startCDATA(), n3.characters(l3, t2.CDATA_START.length, l3.length - t2.CDATA_START.length - t2.CDATA_END.length), n3.endCDATA(), i3.getIndex()) : a3.fatalError("CDATA outside of element") : a3.fatalError("Invalid CDATA starting at position " + r3);
        case "D":
          if (n3.doc && n3.doc.documentElement) return a3.fatalError("Doctype not allowed inside or after documentElement at position " + i3.getIndex());
          if (o3 ? !i3.substringStartsWithCaseInsensitive(t2.DOCTYPE_DECL_START) : !i3.substringStartsWith(t2.DOCTYPE_DECL_START)) return a3.fatalError("Expected " + t2.DOCTYPE_DECL_START + " at position " + i3.getIndex());
          if (i3.skip(t2.DOCTYPE_DECL_START.length), i3.skipBlanks() < 1) return a3.fatalError("Expected whitespace after " + t2.DOCTYPE_DECL_START + " at position " + i3.getIndex());
          var c3 = { name: void 0, publicId: void 0, systemId: void 0, internalSubset: void 0 };
          if (c3.name = i3.getMatch(t2.Name), !c3.name) return a3.fatalError("doctype name missing or contains unexpected characters at position " + i3.getIndex());
          if (o3 && "html" !== c3.name.toLowerCase() && a3.warning("Unexpected DOCTYPE in HTML document at position " + i3.getIndex()), i3.skipBlanks(), i3.substringStartsWith(t2.PUBLIC) || i3.substringStartsWith(t2.SYSTEM)) {
            var u3 = t2.ExternalID_match.exec(i3.substringFromIndex());
            if (!u3) return a3.fatalError("doctype external id is not well-formed at position " + i3.getIndex());
            void 0 !== u3.groups.SystemLiteralOnly ? c3.systemId = u3.groups.SystemLiteralOnly : (c3.systemId = u3.groups.SystemLiteral, c3.publicId = u3.groups.PubidLiteral), i3.skip(u3[0].length);
          } else if (o3 && i3.substringStartsWithCaseInsensitive(t2.SYSTEM)) {
            if (i3.skip(t2.SYSTEM.length), i3.skipBlanks() < 1) return a3.fatalError("Expected whitespace after " + t2.SYSTEM + " at position " + i3.getIndex());
            if (c3.systemId = i3.getMatch(t2.ABOUT_LEGACY_COMPAT_SystemLiteral), !c3.systemId) return a3.fatalError("Expected " + t2.ABOUT_LEGACY_COMPAT + " in single or double quotes after " + t2.SYSTEM + " at position " + i3.getIndex());
          }
          return o3 && c3.systemId && !t2.ABOUT_LEGACY_COMPAT_SystemLiteral.test(c3.systemId) && a3.warning("Unexpected doctype.systemId in HTML document at position " + i3.getIndex()), o3 || (i3.skipBlanks(), c3.internalSubset = (function(e4, r4) {
            function n4(e5, r5) {
              var n5 = t2.PI.exec(e5.substringFromIndex());
              return n5 ? "xml" === n5[1].toLowerCase() ? r5.fatalError("xml declaration is only allowed at the start of the document, but found at position " + e5.getIndex()) : (e5.skip(n5[0].length), n5[0]) : r5.fatalError("processing instruction is not well-formed at position " + e5.getIndex());
            }
            var a4 = e4.getSource();
            if ("[" === e4.char()) {
              e4.skip(1);
              for (var o4 = e4.getIndex(); e4.getIndex() < a4.length; ) {
                if (e4.skipBlanks(), "]" === e4.char()) {
                  var i4 = a4.substring(o4, e4.getIndex());
                  return e4.skip(1), i4;
                }
                var s4 = null;
                if ("<" === e4.char() && "!" === e4.char(1)) switch (e4.char(2)) {
                  case "E":
                    "L" === e4.char(3) ? s4 = e4.getMatch(t2.elementdecl) : "N" === e4.char(3) && (s4 = e4.getMatch(t2.EntityDecl));
                    break;
                  case "A":
                    s4 = e4.getMatch(t2.AttlistDecl);
                    break;
                  case "N":
                    s4 = e4.getMatch(t2.NotationDecl);
                    break;
                  case "-":
                    s4 = e4.getMatch(t2.Comment);
                }
                else if ("<" === e4.char() && "?" === e4.char(1)) s4 = n4(e4, r4);
                else {
                  if ("%" !== e4.char()) return r4.fatalError("Error detected in Markup declaration");
                  s4 = e4.getMatch(t2.PEReference);
                }
                if (!s4) return r4.fatalError("Error in internal subset at position " + e4.getIndex());
              }
              return r4.fatalError("doctype internal subset is not well-formed, missing ]");
            }
          })(i3, a3)), i3.skipBlanks(), ">" !== i3.char() ? a3.fatalError("doctype not terminated with > at position " + i3.getIndex()) : (i3.skip(1), n3.startDTD(c3.name, c3.publicId, c3.systemId, c3.internalSubset), n3.endDTD(), i3.getIndex());
        default:
          return a3.fatalError('Not well-formed XML starting with "<!" at position ' + r3);
      }
    }
    function E2(e3, r3, n3, a3) {
      var o3 = e3.substring(r3).match(t2.PI);
      if (!o3) return a3.fatalError("Invalid processing instruction starting at position " + r3);
      if ("xml" === o3[1].toLowerCase()) {
        if (r3 > 0) return a3.fatalError("processing instruction at position " + r3 + " is an xml declaration which is only at the start of the document");
        if (!t2.XMLDecl.test(e3.substring(r3))) return a3.fatalError("xml declaration is not well-formed");
      }
      return n3.processingInstruction(o3[1], o3[2]), r3 + o3[0].length;
    }
    function b2() {
      this.attributeNames = /* @__PURE__ */ Object.create(null);
    }
    return b2.prototype = { setTagName: function(e3) {
      if (!t2.QName_exact.test(e3)) throw new Error("invalid tagName:" + e3);
      this.tagName = e3;
    }, addValue: function(e3, r3, n3) {
      if (!t2.QName_exact.test(e3)) throw new Error("invalid attribute:" + e3);
      this.attributeNames[e3] = this.length, this[this.length++] = { qName: e3, value: r3, offset: n3 };
    }, length: 0, getLocalName: function(e3) {
      return this[e3].localName;
    }, getLocator: function(e3) {
      return this[e3].locator;
    }, getQName: function(e3) {
      return this[e3].qName;
    }, getURI: function(e3) {
      return this[e3].uri;
    }, getValue: function(e3) {
      return this[e3].value;
    } }, be.XMLReader = u2, be.parseUtils = g2, be.parseDoctypeCommentOrCData = w2, be;
  }
  function Ae() {
    if (we) return pe;
    we = 1;
    var e2 = ne(), t2 = de(), r2 = ie(), n2 = xe(), a2 = ve(), o2 = t2.DOMImplementation, i2 = e2.hasDefaultHTMLNamespace, s2 = e2.isHTMLMimeType, l2 = e2.isValidMimeType, c2 = e2.MIME_TYPE, u2 = e2.NAMESPACE, h2 = r2.ParseError, d2 = a2.XMLReader;
    function m2(e3) {
      return e3.replace(/\r[\n\u0085]/g, "\n").replace(/[\r\u0085\u2028\u2029]/g, "\n");
    }
    function p2(t3) {
      if (void 0 === (t3 = t3 || {}).locator && (t3.locator = true), this.assign = t3.assign || e2.assign, this.domHandler = t3.domHandler || f2, this.onError = t3.onError || t3.errorHandler, t3.errorHandler && "function" != typeof t3.errorHandler) throw new TypeError("errorHandler object is no longer supported, switch to onError!");
      t3.errorHandler && t3.errorHandler("warning", "The `errorHandler` option has been deprecated, use `onError` instead!", this), this.normalizeLineEndings = t3.normalizeLineEndings || m2, this.locator = !!t3.locator, this.xmlns = this.assign(/* @__PURE__ */ Object.create(null), t3.xmlns);
    }
    function f2(e3) {
      var t3 = e3 || {};
      this.mimeType = t3.mimeType || c2.XML_APPLICATION, this.defaultNamespace = t3.defaultNamespace || null, this.cdata = false, this.currentElement = void 0, this.doc = void 0, this.locator = void 0, this.onError = t3.onError;
    }
    function x2(e3, t3) {
      t3.lineNumber = e3.lineNumber, t3.columnNumber = e3.columnNumber;
    }
    function g2(e3, t3, r3) {
      return "string" == typeof e3 ? e3.substr(t3, r3) : e3.length >= t3 + r3 || t3 ? new java.lang.String(e3, t3, r3) + "" : e3;
    }
    function w2(e3, t3) {
      e3.currentElement ? e3.currentElement.appendChild(t3) : e3.doc.appendChild(t3);
    }
    return p2.prototype.parseFromString = function(t3, r3) {
      if (!l2(r3)) throw new TypeError('DOMParser.parseFromString: the provided mimeType "' + r3 + '" is not valid.');
      var a3 = this.assign(/* @__PURE__ */ Object.create(null), this.xmlns), o3 = n2.XML_ENTITIES, s3 = a3[""] || null;
      i2(r3) ? (o3 = n2.HTML_ENTITIES, s3 = u2.HTML) : r3 === c2.XML_SVG_IMAGE && (s3 = u2.SVG), a3[""] = s3, a3.xml = a3.xml || u2.XML;
      var h3 = new this.domHandler({ mimeType: r3, defaultNamespace: s3, onError: this.onError }), m3 = this.locator ? {} : void 0;
      this.locator && h3.setDocumentLocator(m3);
      var p3 = new d2();
      return p3.errorHandler = h3, p3.domBuilder = h3, !e2.isHTMLMimeType(r3) && "string" != typeof t3 && p3.errorHandler.fatalError("source is not a string"), p3.parse(this.normalizeLineEndings(String(t3)), a3, o3), h3.doc.documentElement || p3.errorHandler.fatalError("missing root element"), h3.doc;
    }, f2.prototype = { startDocument: function() {
      var e3 = new o2();
      this.doc = s2(this.mimeType) ? e3.createHTMLDocument(false) : e3.createDocument(this.defaultNamespace, "");
    }, startElement: function(e3, t3, r3, n3) {
      var a3 = this.doc, o3 = a3.createElementNS(e3, r3 || t3), i3 = n3.length;
      w2(this, o3), this.currentElement = o3, this.locator && x2(this.locator, o3);
      for (var s3 = 0; s3 < i3; s3++) {
        e3 = n3.getURI(s3);
        var l3 = n3.getValue(s3), c3 = (r3 = n3.getQName(s3), a3.createAttributeNS(e3, r3));
        this.locator && x2(n3.getLocator(s3), c3), c3.value = c3.nodeValue = l3, o3.setAttributeNode(c3);
      }
    }, endElement: function(e3, t3, r3) {
      this.currentElement = this.currentElement.parentNode;
    }, startPrefixMapping: function(e3, t3) {
    }, endPrefixMapping: function(e3) {
    }, processingInstruction: function(e3, t3) {
      var r3 = this.doc.createProcessingInstruction(e3, t3);
      this.locator && x2(this.locator, r3), w2(this, r3);
    }, ignorableWhitespace: function(e3, t3, r3) {
    }, characters: function(e3, t3, r3) {
      if (e3 = g2.apply(this, arguments)) {
        if (this.cdata) var n3 = this.doc.createCDATASection(e3);
        else n3 = this.doc.createTextNode(e3);
        this.currentElement ? this.currentElement.appendChild(n3) : /^\s*$/.test(e3) && this.doc.appendChild(n3), this.locator && x2(this.locator, n3);
      }
    }, skippedEntity: function(e3) {
    }, endDocument: function() {
      this.doc.normalize();
    }, setDocumentLocator: function(e3) {
      e3 && (e3.lineNumber = 0), this.locator = e3;
    }, comment: function(e3, t3, r3) {
      e3 = g2.apply(this, arguments);
      var n3 = this.doc.createComment(e3);
      this.locator && x2(this.locator, n3), w2(this, n3);
    }, startCDATA: function() {
      this.cdata = true;
    }, endCDATA: function() {
      this.cdata = false;
    }, startDTD: function(e3, t3, r3, n3) {
      var a3 = this.doc.implementation;
      if (a3 && a3.createDocumentType) {
        var o3 = a3.createDocumentType(e3, t3, r3, n3);
        this.locator && x2(this.locator, o3), w2(this, o3), this.doc.doctype = o3;
      }
    }, reportError: function(e3, t3) {
      if ("function" == typeof this.onError) try {
        this.onError(e3, t3, this);
      } catch (r3) {
        throw new h2("Reporting " + e3 + ' "' + t3 + '" caused ' + r3, this.locator);
      }
      else console.error("[xmldom " + e3 + "]	" + t3, (function(e4) {
        if (e4) return "\n@#[line:" + e4.lineNumber + ",col:" + e4.columnNumber + "]";
      })(this.locator));
    }, warning: function(e3) {
      this.reportError("warning", e3);
    }, error: function(e3) {
      this.reportError("error", e3);
    }, fatalError: function(e3) {
      throw this.reportError("fatalError", e3), new h2(e3, this.locator);
    } }, "endDTD,startEntity,endEntity,attributeDecl,elementDecl,externalEntityDecl,internalEntityDecl,resolveEntity,getExternalSubset,notationDecl,unparsedEntityDecl".replace(/\w+/g, function(e3) {
      f2.prototype[e3] = function() {
        return null;
      };
    }), pe.__DOMHandler = f2, pe.DOMParser = p2, pe.normalizeLineEndings = m2, pe.onErrorStopParsing = function(e3) {
      if ("error" === e3) throw "onErrorStopParsing";
    }, pe.onWarningStopParsing = function() {
      throw "onWarningStopParsing";
    }, pe;
  }
  var Ce = (function() {
    if (Ee) return te;
    Ee = 1;
    var e2 = ne();
    te.assign = e2.assign, te.hasDefaultHTMLNamespace = e2.hasDefaultHTMLNamespace, te.isHTMLMimeType = e2.isHTMLMimeType, te.isValidMimeType = e2.isValidMimeType, te.MIME_TYPE = e2.MIME_TYPE, te.NAMESPACE = e2.NAMESPACE;
    var t2 = ie();
    te.DOMException = t2.DOMException, te.DOMExceptionName = t2.DOMExceptionName, te.ExceptionCode = t2.ExceptionCode, te.ParseError = t2.ParseError;
    var r2 = de();
    te.Attr = r2.Attr, te.CDATASection = r2.CDATASection, te.CharacterData = r2.CharacterData, te.Comment = r2.Comment, te.Document = r2.Document, te.DocumentFragment = r2.DocumentFragment, te.DocumentType = r2.DocumentType, te.DOMImplementation = r2.DOMImplementation, te.Element = r2.Element, te.Entity = r2.Entity, te.EntityReference = r2.EntityReference, te.LiveNodeList = r2.LiveNodeList, te.NamedNodeMap = r2.NamedNodeMap, te.Node = r2.Node, te.NodeList = r2.NodeList, te.Notation = r2.Notation, te.ProcessingInstruction = r2.ProcessingInstruction, te.Text = r2.Text, te.XMLSerializer = r2.XMLSerializer;
    var n2 = Ae();
    return te.DOMParser = n2.DOMParser, te.normalizeLineEndings = n2.normalizeLineEndings, te.onErrorStopParsing = n2.onErrorStopParsing, te.onWarningStopParsing = n2.onWarningStopParsing, te;
  })();
  class Te {
    constructor(e2, t2) {
      this._xml = "", this._elementsConvertor = e2, this._errorHandler = t2, this._xmlDOM = new Ce.DOMParser({ onError: (e3, t3) => this._fixError(t3) });
    }
    convert(e2) {
      return this._xml = this._removeLineBreaks(e2), this._xml = this._removeMsWordPrefixes(this._xml), this._elementsConvertor.convert(this._mathMLElements);
    }
    _fixError(e2) {
      this._xml = this._errorHandler.fixError(this._xml, e2);
    }
    _removeLineBreaks(e2) {
      return e2.replace(/\n|\r\n|\r/g, "");
    }
    _removeMsWordPrefixes(e2) {
      return e2.replace(/mml:/g, "");
    }
    get _mathMLElements() {
      let e2 = this._parse();
      this._errorHandler.isThereAnyErrors() && (this._errorHandler.cleanErrors(), e2 = this._parse());
      const t2 = null == e2 ? void 0 : e2.getElementsByTagName("math");
      return t2 ? Array.from(t2) : [];
    }
    _parse() {
      try {
        return this._xmlDOM.parseFromString(this._xml, "text/xml");
      } catch (e2) {
        return;
      }
    }
  }
  class Ne {
    constructor() {
      this._errors = [];
    }
    fixError(e2, t2) {
      return this._isMissingAttributeValueError(t2) ? (this._errors.push(t2), this._fixMissingAttribute(t2, e2)) : e2;
    }
    isThereAnyErrors() {
      return this._errors.length > 0;
    }
    cleanErrors() {
      this._errors = [];
    }
    _fixMissingAttribute(e2, t2) {
      const r2 = this._attributeNameFromError(e2);
      if (r2) return t2.replace(this._matchMissingValueForAttribute(r2), "");
      for (; this._mathGenericMissingValue().exec(t2); ) t2 = t2.replace(this._mathGenericMissingValue(), "$1$3");
      return t2;
    }
    _attributeNameFromError(e2) {
      var t2;
      return null === (t2 = e2.match(/attribute "([^"]+)" missed value/)) || void 0 === t2 ? void 0 : t2[1];
    }
    _matchMissingValueForAttribute(e2) {
      return new RegExp(`(${e2}=(?!("|')))|(${e2}(?!("|')))`, "gm");
    }
    _mathGenericMissingValue() {
      return /(\<.* )(\w+=(?!\"|\'))(.*\>)/gm;
    }
    _isMissingAttributeValueError(e2) {
      return !!e2.includes("attribute") && !!e2.includes("missed") || e2.includes("attribute value missed") || e2.includes(`AttValue: ' or " expected`);
    }
  }
  class _e {
    convert(e2) {
      const t2 = [], r2 = [];
      for (let n2 = e2.length - 1; n2 >= 0; n2--) r2.push({ el: e2[n2], target: t2 });
      for (; r2.length > 0; ) {
        const { el: e3, target: t3 } = r2.pop();
        if (void 0 === e3.tagName) continue;
        const n2 = this._convertElement(e3);
        if (t3.push(n2), !this._hasElementChild(e3)) continue;
        const a2 = Array.from(e3.childNodes);
        for (let e4 = a2.length - 1; e4 >= 0; e4--) r2.push({ el: a2[e4], target: n2.children });
      }
      return t2;
    }
    _convertElement(e2) {
      return { name: e2.tagName, attributes: this._convertElementAttributes(e2.attributes), value: this._hasElementChild(e2) ? "" : e2.textContent || "", children: [] };
    }
    _convertElementAttributes(e2) {
      return Array.from(e2).reduce((e3, t2) => Object.assign({ [t2.nodeName]: t2.nodeValue === t2.nodeName ? "" : t2.nodeValue }, e3), {});
    }
    _hasElementChild(e2) {
      const t2 = e2.childNodes;
      return !!t2 && 0 !== t2.length && this._isThereAnyNoTextNode(t2);
    }
    _isThereAnyNoTextNode(e2) {
      return Array.from(e2).some((e3) => "#text" !== e3.nodeName);
    }
  }
  e.MathMLToLaTeX = class {
    static convert(e2) {
      return (() => {
        const e3 = new _e(), t2 = new Ne();
        return new Te(e3, t2);
      })().convert(e2).map((e3) => ((e4) => {
        var t2, n2;
        for (const t3 of K(e4)) t3.normalize();
        const a2 = /* @__PURE__ */ new Map(), o2 = [{ node: e4, visited: false }], i2 = r(a2);
        try {
          for (; o2.length > 0; ) {
            const e5 = o2[o2.length - 1];
            if (!e5.visited) {
              e5.visited = true;
              const r2 = null !== (t2 = e5.node.children) && void 0 !== t2 ? t2 : [];
              for (let e6 = r2.length - 1; e6 >= 0; e6--) o2.push({ node: r2[e6], visited: false });
              continue;
            }
            o2.pop(), a2.set(e5.node, new G(e5.node).toLatexConverter().convert());
          }
        } finally {
          r(i2);
        }
        return null !== (n2 = a2.get(e4)) && void 0 !== n2 ? n2 : "";
      })(e3)).join("").trim();
    }
  };
});
