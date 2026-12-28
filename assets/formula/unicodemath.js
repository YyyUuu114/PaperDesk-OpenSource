var UnicodeMathML = (() => {
  var __defProp = Object.defineProperty;
  var __getOwnPropNames = Object.getOwnPropertyNames;
  var __getOwnPropSymbols = Object.getOwnPropertySymbols;
  var __hasOwnProp = Object.prototype.hasOwnProperty;
  var __propIsEnum = Object.prototype.propertyIsEnumerable;
  var __defNormalProp = (obj, key, value) => key in obj ? __defProp(obj, key, { enumerable: true, configurable: true, writable: true, value }) : obj[key] = value;
  var __spreadValues = (a, b) => {
    for (var prop in b || (b = {}))
      if (__hasOwnProp.call(b, prop))
        __defNormalProp(a, prop, b[prop]);
    if (__getOwnPropSymbols)
      for (var prop of __getOwnPropSymbols(b)) {
        if (__propIsEnum.call(b, prop))
          __defNormalProp(a, prop, b[prop]);
      }
    return a;
  };
  var __commonJS = (cb, mod) => function __require() {
    try {
      return mod || (0, cb[__getOwnPropNames(cb)[0]])((mod = { exports: {} }).exports, mod), mod.exports;
    } catch (e) {
      throw mod = 0, e;
    }
  };

  // unicodemathml-1.0.7/package/unicodemathml-parser.js
  var require_unicodemathml_parser = __commonJS({
    "unicodemathml-1.0.7/package/unicodemathml-parser.js"(exports, module) {
      (function(root) {
        "use strict";
        function peg$subclass(child, parent) {
          function ctor() {
            this.constructor = child;
          }
          ctor.prototype = parent.prototype;
          child.prototype = new ctor();
        }
        function peg$SyntaxError(message, expected, found, location) {
          this.message = message;
          this.expected = expected;
          this.found = found;
          this.location = location;
          this.name = "SyntaxError";
          if (typeof Error.captureStackTrace === "function") {
            Error.captureStackTrace(this, peg$SyntaxError);
          }
        }
        peg$subclass(peg$SyntaxError, Error);
        peg$SyntaxError.buildMessage = function(expected, found) {
          var DESCRIBE_EXPECTATION_FNS = {
            literal: function(expectation) {
              return '"' + literalEscape(expectation.text) + '"';
            },
            "class": function(expectation) {
              var escapedParts = "", i;
              for (i = 0; i < expectation.parts.length; i++) {
                escapedParts += expectation.parts[i] instanceof Array ? classEscape(expectation.parts[i][0]) + "-" + classEscape(expectation.parts[i][1]) : classEscape(expectation.parts[i]);
              }
              return "[" + (expectation.inverted ? "^" : "") + escapedParts + "]";
            },
            any: function(expectation) {
              return "any character";
            },
            end: function(expectation) {
              return "end of input";
            },
            other: function(expectation) {
              return expectation.description;
            }
          };
          function hex(ch) {
            return ch.charCodeAt(0).toString(16).toUpperCase();
          }
          function literalEscape(s) {
            return s.replace(/\\/g, "\\\\").replace(/"/g, '\\"').replace(/\0/g, "\\0").replace(/\t/g, "\\t").replace(/\n/g, "\\n").replace(/\r/g, "\\r").replace(/[\x00-\x0F]/g, function(ch) {
              return "\\x0" + hex(ch);
            }).replace(/[\x10-\x1F\x7F-\x9F]/g, function(ch) {
              return "\\x" + hex(ch);
            });
          }
          function classEscape(s) {
            return s.replace(/\\/g, "\\\\").replace(/\]/g, "\\]").replace(/\^/g, "\\^").replace(/-/g, "\\-").replace(/\0/g, "\\0").replace(/\t/g, "\\t").replace(/\n/g, "\\n").replace(/\r/g, "\\r").replace(/[\x00-\x0F]/g, function(ch) {
              return "\\x0" + hex(ch);
            }).replace(/[\x10-\x1F\x7F-\x9F]/g, function(ch) {
              return "\\x" + hex(ch);
            });
          }
          function describeExpectation(expectation) {
            return DESCRIBE_EXPECTATION_FNS[expectation.type](expectation);
          }
          function describeExpected(expected2) {
            var descriptions = new Array(expected2.length), i, j;
            for (i = 0; i < expected2.length; i++) {
              descriptions[i] = describeExpectation(expected2[i]);
            }
            descriptions.sort();
            if (descriptions.length > 0) {
              for (i = 1, j = 1; i < descriptions.length; i++) {
                if (descriptions[i - 1] !== descriptions[i]) {
                  descriptions[j] = descriptions[i];
                  j++;
                }
              }
              descriptions.length = j;
            }
            switch (descriptions.length) {
              case 1:
                return descriptions[0];
              case 2:
                return descriptions[0] + " or " + descriptions[1];
              default:
                return descriptions.slice(0, -1).join(", ") + ", or " + descriptions[descriptions.length - 1];
            }
          }
          function describeFound(found2) {
            return found2 ? '"' + literalEscape(found2) + '"' : "end of input";
          }
          return "Expected " + describeExpected(expected) + " but " + describeFound(found) + " found.";
        };
        function peg$parse(input, options) {
          options = options !== void 0 ? options : {};
          var peg$FAILED = {}, peg$startRuleFunctions = { unicodemath: peg$parseunicodemath }, peg$startRuleFunction = peg$parseunicodemath, peg$c0 = "\n", peg$c1 = peg$literalExpectation("\n", false), peg$c2 = function(c, n) {
            return { unicodemath: { content: flatten(c.map((e) => [e[0]].concat(e[1]))), eqnumber: n } };
          }, peg$c3 = function(n) {
            return n.map((x) => ({ newline: null }));
          }, peg$c4 = function(n) {
            return n.map((x) => x[1]).join("");
          }, peg$c5 = /^[0-9]/, peg$c6 = peg$classExpectation([["0", "9"]], false, false), peg$c7 = function(n) {
            return parseInt(n.join(""));
          }, peg$c8 = " ", peg$c9 = peg$literalExpectation(" ", false), peg$c10 = function(w) {
            return w.join("");
          }, peg$c11 = /^[\u208A\u208B]/, peg$c12 = peg$classExpectation(["\u208A", "\u208B"], false, false), peg$c13 = /^[\u2080\u2081\u2082\u2083\u2084\u2085\u2086\u2087\u2088\u2089]/, peg$c14 = peg$classExpectation(["\u2080", "\u2081", "\u2082", "\u2083", "\u2084", "\u2085", "\u2086", "\u2087", "\u2088", "\u2089"], false, false), peg$c15 = function(s, n) {
            var nPrime = { number: replaceMap("\u2080\u2081\u2082\u2083\u2084\u2085\u2086\u2087\u2088\u2089", "0123456789", n) };
            if (s) {
              return [{ operator: replaceMap("\u208A\u208B", "+-", s) }, nPrime];
            }
            return nPrime;
          }, peg$c16 = /^[\u2090\u2091\u2095\u1D62\u2C7C\u2096\u2097\u2098\u2099\u2092\u209A\u1D63\u209B\u209C\u1D64\u1D65\u2093]/, peg$c17 = peg$classExpectation(["\u2090", "\u2091", "\u2095", "\u1D62", "\u2C7C", "\u2096", "\u2097", "\u2098", "\u2099", "\u2092", "\u209A", "\u1D63", "\u209B", "\u209C", "\u1D64", "\u1D65", "\u2093"], false, false), peg$c18 = function(a) {
            return { atoms: { chars: replaceMap("\u2090\u2091\u2095\u1D62\u2C7C\u2096\u2097\u2098\u2099\u2092\u209A\u1D63\u209B\u209C\u1D64\u1D65\u2093", "aehijklmnoprstuvx", a) } };
          }, peg$c19 = "\u208A\u208B", peg$c20 = peg$literalExpectation("\u208A\u208B", false), peg$c21 = function(o) {
            return { operator: "\xB1" };
          }, peg$c22 = "\u208B\u208A", peg$c23 = peg$literalExpectation("\u208B\u208A", false), peg$c24 = function(o) {
            return { operator: "\u2213" };
          }, peg$c25 = /^[\u208A\u208B\u208C]/, peg$c26 = peg$classExpectation(["\u208A", "\u208B", "\u208C"], false, false), peg$c27 = function(o) {
            return { operator: replaceMap("\u208A\u208B\u208C", "+-=", o) };
          }, peg$c28 = "\u208D", peg$c29 = peg$literalExpectation("\u208D", false), peg$c30 = "\u208E", peg$c31 = peg$literalExpectation("\u208E", false), peg$c32 = function(e) {
            return { bracketed: { open: "(", close: ")", content: e } };
          }, peg$c33 = function(ex) {
            return { expr: ex };
          }, peg$c34 = /^[\u207A\u207B]/, peg$c35 = peg$classExpectation(["\u207A", "\u207B"], false, false), peg$c36 = /^[\u2070\xB9\xB2\xB3\u2074\u2075\u2076\u2077\u2078\u2079]/, peg$c37 = peg$classExpectation(["\u2070", "\xB9", "\xB2", "\xB3", "\u2074", "\u2075", "\u2076", "\u2077", "\u2078", "\u2079"], false, false), peg$c38 = function(s, n) {
            var nPrime = { number: replaceMap("\u2070\xB9\xB2\xB3\u2074\u2075\u2076\u2077\u2078\u2079", "0123456789", n) };
            if (s) {
              return [{ operator: replaceMap("\u207A\u207B", "+-", s) }, nPrime];
            }
            return nPrime;
          }, peg$c39 = /^[\u1D43\u1D47\u1D9C\u1D48\u1D49\u1DA0\u1D4D\u02B0\u2071\u02B2\u1D4F\u02E1\u1D50\u207F\u1D52\u1D56\u02B3\u02E2\u1D57\u1D58\u1D5B\u02B7\u02E3\u02B8\u1DBB]/, peg$c40 = peg$classExpectation(["\u1D43", "\u1D47", "\u1D9C", "\u1D48", "\u1D49", "\u1DA0", "\u1D4D", "\u02B0", "\u2071", "\u02B2", "\u1D4F", "\u02E1", "\u1D50", "\u207F", "\u1D52", "\u1D56", "\u02B3", "\u02E2", "\u1D57", "\u1D58", "\u1D5B", "\u02B7", "\u02E3", "\u02B8", "\u1DBB"], false, false), peg$c41 = function(a) {
            return { atoms: { chars: replaceMap("\u1D43\u1D47\u1D9C\u1D48\u1D49\u1DA0\u1D4D\u02B0\u2071\u02B2\u1D4F\u02E1\u1D50\u207F\u1D52\u1D56\u02B3\u02E2\u1D57\u1D58\u1D5B\u02B7\u02E3\u02B8\u1DBB", "abcdefghijklmnoprstuvwxyz", a) } };
          }, peg$c42 = "\u207A\u207B", peg$c43 = peg$literalExpectation("\u207A\u207B", false), peg$c44 = "\u207B\u207A", peg$c45 = peg$literalExpectation("\u207B\u207A", false), peg$c46 = /^[\u207A\u207B\u207C]/, peg$c47 = peg$classExpectation(["\u207A", "\u207B", "\u207C"], false, false), peg$c48 = function(o) {
            return { operator: replaceMap("\u207A\u207B\u207C", "+-=", o) };
          }, peg$c49 = "\u207D", peg$c50 = peg$literalExpectation("\u207D", false), peg$c51 = "\u207E", peg$c52 = peg$literalExpectation("\u207E", false), peg$c53 = "", peg$c54 = peg$anyExpectation(), peg$c55 = /^[0-9\u0660-\u0669\u06F0-\u06F9\u07C0-\u07C9\u0966-\u096F\u09E6-\u09EF\u0A66-\u0A6F\u0AE6-\u0AEF\u0B66-\u0B6F\u0BE6-\u0BEF\u0C66-\u0C6F\u0CE6-\u0CEF\u0D66-\u0D6F\u0DE6-\u0DEF\u0E50-\u0E59\u0ED0-\u0ED9\u0F20-\u0F29\u1040-\u1049\u1090-\u1099\u17E0-\u17E9\u1810-\u1819\u1946-\u194F\u19D0-\u19D9\u1A80-\u1A89\u1A90-\u1A99\u1B50-\u1B59\u1BB0-\u1BB9\u1C40-\u1C49\u1C50-\u1C59\uA620-\uA629\uA8D0-\uA8D9\uA900-\uA909\uA9D0-\uA9D9\uA9F0-\uA9F9\uAA50-\uAA59\uABF0-\uABF9\uFF10-\uFF19]/, peg$c56 = peg$classExpectation([["0", "9"], ["\u0660", "\u0669"], ["\u06F0", "\u06F9"], ["\u07C0", "\u07C9"], ["\u0966", "\u096F"], ["\u09E6", "\u09EF"], ["\u0A66", "\u0A6F"], ["\u0AE6", "\u0AEF"], ["\u0B66", "\u0B6F"], ["\u0BE6", "\u0BEF"], ["\u0C66", "\u0C6F"], ["\u0CE6", "\u0CEF"], ["\u0D66", "\u0D6F"], ["\u0DE6", "\u0DEF"], ["\u0E50", "\u0E59"], ["\u0ED0", "\u0ED9"], ["\u0F20", "\u0F29"], ["\u1040", "\u1049"], ["\u1090", "\u1099"], ["\u17E0", "\u17E9"], ["\u1810", "\u1819"], ["\u1946", "\u194F"], ["\u19D0", "\u19D9"], ["\u1A80", "\u1A89"], ["\u1A90", "\u1A99"], ["\u1B50", "\u1B59"], ["\u1BB0", "\u1BB9"], ["\u1C40", "\u1C49"], ["\u1C50", "\u1C59"], ["\uA620", "\uA629"], ["\uA8D0", "\uA8D9"], ["\uA900", "\uA909"], ["\uA9D0", "\uA9D9"], ["\uA9F0", "\uA9F9"], ["\uAA50", "\uAA59"], ["\uABF0", "\uABF9"], ["\uFF10", "\uFF19"]], false, false), peg$c57 = /^[A-Za-z]/, peg$c58 = peg$classExpectation([["A", "Z"], ["a", "z"]], false, false), peg$c59 = /^[\uE000-\uE3FF\u2102-\u2131\u2133\u2134\uE900-\uE9FF]/, peg$c60 = peg$classExpectation([["\uE000", "\uE3FF"], ["\u2102", "\u2131"], "\u2133", "\u2134", ["\uE900", "\uE9FF"]], false, false), peg$c61 = /^[\u231A-\u231B\u23E9-\u23EC\u23F0\u23F3\u25FD-\u25FE\u2614-\u2615\u2648-\u2653\u267F\u2693\u26A1\u26AA-\u26AB\u26BD-\u26BE\u26C4-\u26C5\u26CE\u26D4\u26EA\u26F2-\u26F3\u26F5\u26FA\u26FD\u2705\u270A-\u270B\u2728\u274C\u274E\u2753-\u2755\u2757\u2795-\u2797\u27B0\u27BF\u2B1B-\u2B1C\u2B50\u2B55\uE400-\uE808]/, peg$c62 = peg$classExpectation([["\u231A", "\u231B"], ["\u23E9", "\u23EC"], "\u23F0", "\u23F3", ["\u25FD", "\u25FE"], ["\u2614", "\u2615"], ["\u2648", "\u2653"], "\u267F", "\u2693", "\u26A1", ["\u26AA", "\u26AB"], ["\u26BD", "\u26BE"], ["\u26C4", "\u26C5"], "\u26CE", "\u26D4", "\u26EA", ["\u26F2", "\u26F3"], "\u26F5", "\u26FA", "\u26FD", "\u2705", ["\u270A", "\u270B"], "\u2728", "\u274C", "\u274E", ["\u2753", "\u2755"], "\u2757", ["\u2795", "\u2797"], "\u27B0", "\u27BF", ["\u2B1B", "\u2B1C"], "\u2B50", "\u2B55", ["\uE400", "\uE808"]], false, false), peg$c63 = /^[\u0391-\u03A9\u03B1-\u03F5]/, peg$c64 = peg$classExpectation([["\u0391", "\u03A9"], ["\u03B1", "\u03F5"]], false, false), peg$c65 = /^[A-Za-z\xAA\xB5\xBA\xC0-\xD6\xD8-\xF6\xF8-\u02AF\u02E4\u02EC\u02EE\u0370-\u0374\u0376\u0377\u037A-\u037D\u037F\u0386\u0388-\u038A\u038C\u038E-\u03A1\u03A3-\u03F5\u03F7-\u0481\u048A-\u052F\u0531-\u0556\u0559\u0560-\u0588\u05D0-\u05EA\u05EF-\u05F2\u0620-\u064A\u066E\u066F\u0671-\u06D3\u06D5\u06E5\u06E6\u06EE\u06EF\u06FA-\u06FC\u06FF\u0710\u0712-\u072F\u074D-\u07A5\u07B1\u07CA-\u07EA\u07F4\u07F5\u07FA\u0800-\u0815\u081A\u0824\u0828\u0840-\u0858\u0860-\u086A\u08A0-\u08B4\u08B6-\u08BD\u0904-\u0939\u093D\u0950\u0958-\u0961\u0971-\u0980\u0985-\u098C\u098F\u0990\u0993-\u09A8\u09AA-\u09B0\u09B2\u09B6-\u09B9\u09BD\u09CE\u09DC\u09DD\u09DF-\u09E1\u09F0\u09F1\u09FC\u0A05-\u0A0A\u0A0F\u0A10\u0A13-\u0A28\u0A2A-\u0A30\u0A32\u0A33\u0A35\u0A36\u0A38\u0A39\u0A59-\u0A5C\u0A5E\u0A72-\u0A74\u0A85-\u0A8D\u0A8F-\u0A91\u0A93-\u0AA8\u0AAA-\u0AB0\u0AB2\u0AB3\u0AB5-\u0AB9\u0ABD\u0AD0\u0AE0\u0AE1\u0AF9\u0B05-\u0B0C\u0B0F\u0B10\u0B13-\u0B28\u0B2A-\u0B30\u0B32\u0B33\u0B35-\u0B39\u0B3D\u0B5C\u0B5D\u0B5F-\u0B61\u0B71\u0B83\u0B85-\u0B8A\u0B8E-\u0B90\u0B92-\u0B95\u0B99\u0B9A\u0B9C\u0B9E\u0B9F\u0BA3\u0BA4\u0BA8-\u0BAA\u0BAE-\u0BB9\u0BD0\u0C05-\u0C0C\u0C0E-\u0C10\u0C12-\u0C28\u0C2A-\u0C39\u0C3D\u0C58-\u0C5A\u0C60\u0C61\u0C80\u0C85-\u0C8C\u0C8E-\u0C90\u0C92-\u0CA8\u0CAA-\u0CB3\u0CB5-\u0CB9\u0CBD\u0CDE\u0CE0\u0CE1\u0CF1\u0CF2\u0D05-\u0D0C\u0D0E-\u0D10\u0D12-\u0D3A\u0D3D\u0D4E\u0D54-\u0D56\u0D5F-\u0D61\u0D7A-\u0D7F\u0D85-\u0D96\u0D9A-\u0DB1\u0DB3-\u0DBB\u0DBD\u0DC0-\u0DC6\u0E01-\u0E30\u0E32\u0E33\u0E40-\u0E46\u0E81\u0E82\u0E84\u0E86-\u0E8A\u0E8C-\u0EA3\u0EA5\u0EA7-\u0EB0\u0EB2\u0EB3\u0EBD\u0EC0-\u0EC4\u0EC6\u0EDC-\u0EDF\u0F00\u0F40-\u0F47\u0F49-\u0F6C\u0F88-\u0F8C\u1000-\u102A\u103F\u1050-\u1055\u105A-\u105D\u1061\u1065\u1066\u106E-\u1070\u1075-\u1081\u108E\u10A0-\u10C5\u10C7\u10CD\u10D0-\u10FA\u10FC-\u1248\u124A-\u124D\u1250-\u1256\u1258\u125A-\u125D\u1260-\u1288\u128A-\u128D\u1290-\u12B0\u12B2-\u12B5\u12B8-\u12BE\u12C0\u12C2-\u12C5\u12C8-\u12D6\u12D8-\u1310\u1312-\u1315\u1318-\u135A\u1380-\u138F\u13A0-\u13F5\u13F8-\u13FD\u1401-\u166C\u166F-\u167F\u1681-\u169A\u16A0-\u16EA\u16F1-\u16F8\u1700-\u170C\u170E-\u1711\u1720-\u1731\u1740-\u1751\u1760-\u176C\u176E-\u1770\u1780-\u17B3\u17D7\u17DC\u1820-\u1878\u1880-\u1884\u1887-\u18A8\u18AA\u18B0-\u18F5\u1900-\u191E\u1950-\u196D\u1970-\u1974\u1980-\u19AB\u19B0-\u19C9\u1A00-\u1A16\u1A20-\u1A54\u1AA7\u1B05-\u1B33\u1B45-\u1B4B\u1B83-\u1BA0\u1BAE\u1BAF\u1BBA-\u1BE5\u1C00-\u1C23\u1C4D-\u1C4F\u1C5A-\u1C7D\u1C80-\u1C88\u1C90-\u1CBA\u1CBD-\u1CBF\u1CE9-\u1CEC\u1CEE-\u1CF3\u1CF5\u1CF6\u1CFA\u1D00-\u1D42\u1D5C-\u1D61\u1D66\u1D9B\u1E00-\u1F15\u1F18-\u1F1D\u1F20-\u1F45\u1F48-\u1F4D\u1F50-\u1F57\u1F59\u1F5B\u1F5D\u1F5F-\u1F7D\u1F80-\u1FB4\u1FB6-\u1FBC\u1FBE\u1FC2-\u1FC4\u1FC6-\u1FCC\u1FD0-\u1FD3\u1FD6-\u1FDB\u1FE0-\u1FEC\u1FF2-\u1FF4\u1FF6-\u1FFC\u2102\u2107\u210A-\u2113\u2115\u2119-\u211D\u2124\u2126\u2128\u212A-\u212D\u212F-\u2139\u213C-\u213F\u2145\u2146\u2147\u2148\u2149\u214E\u2183\u2184\u2202\u22BA\u24A1\u2B1A\u2C00-\u2C2E\u2C30-\u2C5E\u2C60-\u2C7B\u2C7D-\u2CE4\u2CEB-\u2CEE\u2CF2\u2CF3\u2D00-\u2D25\u2D27\u2D2D\u2D30-\u2D67\u2D6F\u2D80-\u2D96\u2DA0-\u2DA6\u2DA8-\u2DAE\u2DB0-\u2DB6\u2DB8-\u2DBE\u2DC0-\u2DC6\u2DC8-\u2DCE\u2DD0-\u2DD6\u2DD8-\u2DDE\u2E2F\u3005\u3006\u3031-\u3035\u303B\u303C\u3041-\u3096\u309D-\u309F\u30A1-\u30FA\u30FC-\u30FF\u3105-\u312F\u3131-\u318E\u31A0-\u31BA\u31F0-\u31FF\u3400-\u4DB5\u4E00-\u9FEF\uA000-\uA48C\uA4D0-\uA4FD\uA500-\uA60C\uA610-\uA61F\uA62A\uA62B\uA640-\uA66E\uA67F-\uA69D\uA6A0-\uA6E5\uA717-\uA71F\uA722-\uA788\uA78B-\uA7BF\uA7C2-\uA7C6\uA7F7-\uA801\uA803-\uA805\uA807-\uA80A\uA80C-\uA822\uA840-\uA873\uA882-\uA8B3\uA8F2-\uA8F7\uA8FB\uA8FD\uA8FE\uA90A-\uA925\uA930-\uA946\uA960-\uA97C\uA984-\uA9B2\uA9CF\uA9E0-\uA9E4\uA9E6-\uA9EF\uA9FA-\uA9FE\uAA00-\uAA28\uAA40-\uAA42\uAA44-\uAA4B\uAA60-\uAA76\uAA7A\uAA7E-\uAAAF\uAAB1\uAAB5\uAAB6\uAAB9-\uAABD\uAAC0\uAAC2\uAADB-\uAADD\uAAE0-\uAAEA\uAAF2-\uAAF4\uAB01-\uAB06\uAB09-\uAB0E\uAB11-\uAB16\uAB20-\uAB26\uAB28-\uAB2E\uAB30-\uAB5A\uAB5C-\uAB67\uAB70-\uABE2\uAC00-\uD7A3\uD7B0-\uD7C6\uD7CB-\uD7FB\uF900-\uFA6D\uFA70-\uFAD9\uFB00-\uFB06\uFB13-\uFB17\uFB1D\uFB1F-\uFB28\uFB2A-\uFB36\uFB38-\uFB3C\uFB3E\uFB40\uFB41\uFB43\uFB44\uFB46-\uFBB1\uFBD3-\uFD3D\uFD50-\uFD8F\uFD92-\uFDC7\uFDF0-\uFDFB\uFE70-\uFE74\uFE76-\uFEFC\uFF21-\uFF3A\uFF41-\uFF5A\uFF66-\uFFBE\uFFC2-\uFFC7\uFFCA-\uFFCF\uFFD2-\uFFD6\uFFDA-\uFFDC]/, peg$c66 = peg$classExpectation([["A", "Z"], ["a", "z"], "\xAA", "\xB5", "\xBA", ["\xC0", "\xD6"], ["\xD8", "\xF6"], ["\xF8", "\u02AF"], "\u02E4", "\u02EC", "\u02EE", ["\u0370", "\u0374"], "\u0376", "\u0377", ["\u037A", "\u037D"], "\u037F", "\u0386", ["\u0388", "\u038A"], "\u038C", ["\u038E", "\u03A1"], ["\u03A3", "\u03F5"], ["\u03F7", "\u0481"], ["\u048A", "\u052F"], ["\u0531", "\u0556"], "\u0559", ["\u0560", "\u0588"], ["\u05D0", "\u05EA"], ["\u05EF", "\u05F2"], ["\u0620", "\u064A"], "\u066E", "\u066F", ["\u0671", "\u06D3"], "\u06D5", "\u06E5", "\u06E6", "\u06EE", "\u06EF", ["\u06FA", "\u06FC"], "\u06FF", "\u0710", ["\u0712", "\u072F"], ["\u074D", "\u07A5"], "\u07B1", ["\u07CA", "\u07EA"], "\u07F4", "\u07F5", "\u07FA", ["\u0800", "\u0815"], "\u081A", "\u0824", "\u0828", ["\u0840", "\u0858"], ["\u0860", "\u086A"], ["\u08A0", "\u08B4"], ["\u08B6", "\u08BD"], ["\u0904", "\u0939"], "\u093D", "\u0950", ["\u0958", "\u0961"], ["\u0971", "\u0980"], ["\u0985", "\u098C"], "\u098F", "\u0990", ["\u0993", "\u09A8"], ["\u09AA", "\u09B0"], "\u09B2", ["\u09B6", "\u09B9"], "\u09BD", "\u09CE", "\u09DC", "\u09DD", ["\u09DF", "\u09E1"], "\u09F0", "\u09F1", "\u09FC", ["\u0A05", "\u0A0A"], "\u0A0F", "\u0A10", ["\u0A13", "\u0A28"], ["\u0A2A", "\u0A30"], "\u0A32", "\u0A33", "\u0A35", "\u0A36", "\u0A38", "\u0A39", ["\u0A59", "\u0A5C"], "\u0A5E", ["\u0A72", "\u0A74"], ["\u0A85", "\u0A8D"], ["\u0A8F", "\u0A91"], ["\u0A93", "\u0AA8"], ["\u0AAA", "\u0AB0"], "\u0AB2", "\u0AB3", ["\u0AB5", "\u0AB9"], "\u0ABD", "\u0AD0", "\u0AE0", "\u0AE1", "\u0AF9", ["\u0B05", "\u0B0C"], "\u0B0F", "\u0B10", ["\u0B13", "\u0B28"], ["\u0B2A", "\u0B30"], "\u0B32", "\u0B33", ["\u0B35", "\u0B39"], "\u0B3D", "\u0B5C", "\u0B5D", ["\u0B5F", "\u0B61"], "\u0B71", "\u0B83", ["\u0B85", "\u0B8A"], ["\u0B8E", "\u0B90"], ["\u0B92", "\u0B95"], "\u0B99", "\u0B9A", "\u0B9C", "\u0B9E", "\u0B9F", "\u0BA3", "\u0BA4", ["\u0BA8", "\u0BAA"], ["\u0BAE", "\u0BB9"], "\u0BD0", ["\u0C05", "\u0C0C"], ["\u0C0E", "\u0C10"], ["\u0C12", "\u0C28"], ["\u0C2A", "\u0C39"], "\u0C3D", ["\u0C58", "\u0C5A"], "\u0C60", "\u0C61", "\u0C80", ["\u0C85", "\u0C8C"], ["\u0C8E", "\u0C90"], ["\u0C92", "\u0CA8"], ["\u0CAA", "\u0CB3"], ["\u0CB5", "\u0CB9"], "\u0CBD", "\u0CDE", "\u0CE0", "\u0CE1", "\u0CF1", "\u0CF2", ["\u0D05", "\u0D0C"], ["\u0D0E", "\u0D10"], ["\u0D12", "\u0D3A"], "\u0D3D", "\u0D4E", ["\u0D54", "\u0D56"], ["\u0D5F", "\u0D61"], ["\u0D7A", "\u0D7F"], ["\u0D85", "\u0D96"], ["\u0D9A", "\u0DB1"], ["\u0DB3", "\u0DBB"], "\u0DBD", ["\u0DC0", "\u0DC6"], ["\u0E01", "\u0E30"], "\u0E32", "\u0E33", ["\u0E40", "\u0E46"], "\u0E81", "\u0E82", "\u0E84", ["\u0E86", "\u0E8A"], ["\u0E8C", "\u0EA3"], "\u0EA5", ["\u0EA7", "\u0EB0"], "\u0EB2", "\u0EB3", "\u0EBD", ["\u0EC0", "\u0EC4"], "\u0EC6", ["\u0EDC", "\u0EDF"], "\u0F00", ["\u0F40", "\u0F47"], ["\u0F49", "\u0F6C"], ["\u0F88", "\u0F8C"], ["\u1000", "\u102A"], "\u103F", ["\u1050", "\u1055"], ["\u105A", "\u105D"], "\u1061", "\u1065", "\u1066", ["\u106E", "\u1070"], ["\u1075", "\u1081"], "\u108E", ["\u10A0", "\u10C5"], "\u10C7", "\u10CD", ["\u10D0", "\u10FA"], ["\u10FC", "\u1248"], ["\u124A", "\u124D"], ["\u1250", "\u1256"], "\u1258", ["\u125A", "\u125D"], ["\u1260", "\u1288"], ["\u128A", "\u128D"], ["\u1290", "\u12B0"], ["\u12B2", "\u12B5"], ["\u12B8", "\u12BE"], "\u12C0", ["\u12C2", "\u12C5"], ["\u12C8", "\u12D6"], ["\u12D8", "\u1310"], ["\u1312", "\u1315"], ["\u1318", "\u135A"], ["\u1380", "\u138F"], ["\u13A0", "\u13F5"], ["\u13F8", "\u13FD"], ["\u1401", "\u166C"], ["\u166F", "\u167F"], ["\u1681", "\u169A"], ["\u16A0", "\u16EA"], ["\u16F1", "\u16F8"], ["\u1700", "\u170C"], ["\u170E", "\u1711"], ["\u1720", "\u1731"], ["\u1740", "\u1751"], ["\u1760", "\u176C"], ["\u176E", "\u1770"], ["\u1780", "\u17B3"], "\u17D7", "\u17DC", ["\u1820", "\u1878"], ["\u1880", "\u1884"], ["\u1887", "\u18A8"], "\u18AA", ["\u18B0", "\u18F5"], ["\u1900", "\u191E"], ["\u1950", "\u196D"], ["\u1970", "\u1974"], ["\u1980", "\u19AB"], ["\u19B0", "\u19C9"], ["\u1A00", "\u1A16"], ["\u1A20", "\u1A54"], "\u1AA7", ["\u1B05", "\u1B33"], ["\u1B45", "\u1B4B"], ["\u1B83", "\u1BA0"], "\u1BAE", "\u1BAF", ["\u1BBA", "\u1BE5"], ["\u1C00", "\u1C23"], ["\u1C4D", "\u1C4F"], ["\u1C5A", "\u1C7D"], ["\u1C80", "\u1C88"], ["\u1C90", "\u1CBA"], ["\u1CBD", "\u1CBF"], ["\u1CE9", "\u1CEC"], ["\u1CEE", "\u1CF3"], "\u1CF5", "\u1CF6", "\u1CFA", ["\u1D00", "\u1D42"], ["\u1D5C", "\u1D61"], "\u1D66", "\u1D9B", ["\u1E00", "\u1F15"], ["\u1F18", "\u1F1D"], ["\u1F20", "\u1F45"], ["\u1F48", "\u1F4D"], ["\u1F50", "\u1F57"], "\u1F59", "\u1F5B", "\u1F5D", ["\u1F5F", "\u1F7D"], ["\u1F80", "\u1FB4"], ["\u1FB6", "\u1FBC"], "\u1FBE", ["\u1FC2", "\u1FC4"], ["\u1FC6", "\u1FCC"], ["\u1FD0", "\u1FD3"], ["\u1FD6", "\u1FDB"], ["\u1FE0", "\u1FEC"], ["\u1FF2", "\u1FF4"], ["\u1FF6", "\u1FFC"], "\u2102", "\u2107", ["\u210A", "\u2113"], "\u2115", ["\u2119", "\u211D"], "\u2124", "\u2126", "\u2128", ["\u212A", "\u212D"], ["\u212F", "\u2139"], ["\u213C", "\u213F"], "\u2145", "\u2146", "\u2147", "\u2148", "\u2149", "\u214E", "\u2183", "\u2184", "\u2202", "\u22BA", "\u24A1", "\u2B1A", ["\u2C00", "\u2C2E"], ["\u2C30", "\u2C5E"], ["\u2C60", "\u2C7B"], ["\u2C7D", "\u2CE4"], ["\u2CEB", "\u2CEE"], "\u2CF2", "\u2CF3", ["\u2D00", "\u2D25"], "\u2D27", "\u2D2D", ["\u2D30", "\u2D67"], "\u2D6F", ["\u2D80", "\u2D96"], ["\u2DA0", "\u2DA6"], ["\u2DA8", "\u2DAE"], ["\u2DB0", "\u2DB6"], ["\u2DB8", "\u2DBE"], ["\u2DC0", "\u2DC6"], ["\u2DC8", "\u2DCE"], ["\u2DD0", "\u2DD6"], ["\u2DD8", "\u2DDE"], "\u2E2F", "\u3005", "\u3006", ["\u3031", "\u3035"], "\u303B", "\u303C", ["\u3041", "\u3096"], ["\u309D", "\u309F"], ["\u30A1", "\u30FA"], ["\u30FC", "\u30FF"], ["\u3105", "\u312F"], ["\u3131", "\u318E"], ["\u31A0", "\u31BA"], ["\u31F0", "\u31FF"], ["\u3400", "\u4DB5"], ["\u4E00", "\u9FEF"], ["\uA000", "\uA48C"], ["\uA4D0", "\uA4FD"], ["\uA500", "\uA60C"], ["\uA610", "\uA61F"], "\uA62A", "\uA62B", ["\uA640", "\uA66E"], ["\uA67F", "\uA69D"], ["\uA6A0", "\uA6E5"], ["\uA717", "\uA71F"], ["\uA722", "\uA788"], ["\uA78B", "\uA7BF"], ["\uA7C2", "\uA7C6"], ["\uA7F7", "\uA801"], ["\uA803", "\uA805"], ["\uA807", "\uA80A"], ["\uA80C", "\uA822"], ["\uA840", "\uA873"], ["\uA882", "\uA8B3"], ["\uA8F2", "\uA8F7"], "\uA8FB", "\uA8FD", "\uA8FE", ["\uA90A", "\uA925"], ["\uA930", "\uA946"], ["\uA960", "\uA97C"], ["\uA984", "\uA9B2"], "\uA9CF", ["\uA9E0", "\uA9E4"], ["\uA9E6", "\uA9EF"], ["\uA9FA", "\uA9FE"], ["\uAA00", "\uAA28"], ["\uAA40", "\uAA42"], ["\uAA44", "\uAA4B"], ["\uAA60", "\uAA76"], "\uAA7A", ["\uAA7E", "\uAAAF"], "\uAAB1", "\uAAB5", "\uAAB6", ["\uAAB9", "\uAABD"], "\uAAC0", "\uAAC2", ["\uAADB", "\uAADD"], ["\uAAE0", "\uAAEA"], ["\uAAF2", "\uAAF4"], ["\uAB01", "\uAB06"], ["\uAB09", "\uAB0E"], ["\uAB11", "\uAB16"], ["\uAB20", "\uAB26"], ["\uAB28", "\uAB2E"], ["\uAB30", "\uAB5A"], ["\uAB5C", "\uAB67"], ["\uAB70", "\uABE2"], ["\uAC00", "\uD7A3"], ["\uD7B0", "\uD7C6"], ["\uD7CB", "\uD7FB"], ["\uF900", "\uFA6D"], ["\uFA70", "\uFAD9"], ["\uFB00", "\uFB06"], ["\uFB13", "\uFB17"], "\uFB1D", ["\uFB1F", "\uFB28"], ["\uFB2A", "\uFB36"], ["\uFB38", "\uFB3C"], "\uFB3E", "\uFB40", "\uFB41", "\uFB43", "\uFB44", ["\uFB46", "\uFBB1"], ["\uFBD3", "\uFD3D"], ["\uFD50", "\uFD8F"], ["\uFD92", "\uFDC7"], ["\uFDF0", "\uFDFB"], ["\uFE70", "\uFE74"], ["\uFE76", "\uFEFC"], ["\uFF21", "\uFF3A"], ["\uFF41", "\uFF5A"], ["\uFF66", "\uFFBE"], ["\uFFC2", "\uFFC7"], ["\uFFCA", "\uFFCF"], ["\uFFD2", "\uFFD6"], ["\uFFDA", "\uFFDC"]], false, false), peg$c67 = /^[\uFE00-\uFE0F]/, peg$c68 = peg$classExpectation([["\uFE00", "\uFE0F"]], false, false), peg$c69 = /^[\u0300-\u036F\u20D0-\u20FF]/, peg$c70 = peg$classExpectation([["\u0300", "\u036F"], ["\u20D0", "\u20FF"]], false, false), peg$c71 = "-", peg$c72 = peg$literalExpectation("-", false), peg$c73 = "\u2212", peg$c74 = peg$literalExpectation("\u2212", false), peg$c75 = "+", peg$c76 = peg$literalExpectation("+", false), peg$c77 = "\u221E", peg$c78 = peg$literalExpectation("\u221E", false), peg$c79 = /^[\u2189\xBD\u2153\u2154\xBC\xBE\u2155\u2156\u2157\u2158\u2159\u215A\u2150\u215B\u215C\u215D\u215E\u2151]/, peg$c80 = peg$classExpectation(["\u2189", "\xBD", "\u2153", "\u2154", "\xBC", "\xBE", "\u2155", "\u2156", "\u2157", "\u2158", "\u2159", "\u215A", "\u2150", "\u215B", "\u215C", "\u215D", "\u215E", "\u2151"], false, false), peg$c81 = /^[\u24A8\u24A9\u24E2\u24C8\u24B1]/, peg$c82 = peg$classExpectation(["\u24A8", "\u24A9", "\u24E2", "\u24C8", "\u24B1"], false, false), peg$c83 = /^[\u249C\u24D2]/, peg$c84 = peg$classExpectation(["\u249C", "\u24D2"], false, false), peg$c85 = "\u2588", peg$c86 = peg$literalExpectation("\u2588", false), peg$c87 = "\u25A0", peg$c88 = peg$literalExpectation("\u25A0", false), peg$c89 = "@", peg$c90 = peg$literalExpectation("@", false), peg$c91 = "&", peg$c92 = peg$literalExpectation("&", false), peg$c93 = "\u24B8", peg$c94 = peg$literalExpectation("\u24B8", false), peg$c95 = /^[([{\u27E8\u3016\u2308\u230A\u2772\u27E6\u27E8\u27EA\u27EC\u27EE\u2983\u2985\u2987\u2989\u298B\u298D\u298F\u2991\u2993\u2995\u2997\u29D8\u29DA\u29FC]/, peg$c96 = peg$classExpectation(["(", "[", "{", "\u27E8", "\u3016", "\u2308", "\u230A", "\u2772", "\u27E6", "\u27E8", "\u27EA", "\u27EC", "\u27EE", "\u2983", "\u2985", "\u2987", "\u2989", "\u298B", "\u298D", "\u298F", "\u2991", "\u2993", "\u2995", "\u2997", "\u29D8", "\u29DA", "\u29FC"], false, false), peg$c97 = /^[)}\u27E9\u3017\u2309\u230B\u2773\u27E7\u27E9\u27EB\u27ED\u27EF\u2984\u2986\u2988\u298A\u298C\u298E\u2990\u2992\u2994\u2996\u2998\u29D9\u29DB\u29FD]/, peg$c98 = peg$classExpectation([")", "}", "\u27E9", "\u3017", "\u2309", "\u230B", "\u2773", "\u27E7", "\u27E9", "\u27EB", "\u27ED", "\u27EF", "\u2984", "\u2986", "\u2988", "\u298A", "\u298C", "\u298E", "\u2990", "\u2992", "\u2994", "\u2996", "\u2998", "\u29D9", "\u29DB", "\u29FD"], false, false), peg$c99 = "]", peg$c100 = peg$literalExpectation("]", false), peg$c101 = ".", peg$c102 = peg$literalExpectation(".", false), peg$c103 = ",", peg$c104 = peg$literalExpectation(",", false), peg$c105 = /^[\u23DC\u23DD\u23DE\u23DF\u23E0\u23E1\u23B4\u23B5\xAF]/, peg$c106 = peg$classExpectation(["\u23DC", "\u23DD", "\u23DE", "\u23DF", "\u23E0", "\u23E1", "\u23B4", "\u23B5", "\xAF"], false, false), peg$c107 = /^[\u2190\u2192\u2194\u21D0\u21D2\u21D4\u21A9\u21AA\u21BC\u21C0\u21BD\u21C1\u22A2\u22A3\u27F5\u27F6\u27F7\u27F8\u27F9\u27FA\u21A6\u22A8]/, peg$c108 = peg$classExpectation(["\u2190", "\u2192", "\u2194", "\u21D0", "\u21D2", "\u21D4", "\u21A9", "\u21AA", "\u21BC", "\u21C0", "\u21BD", "\u21C1", "\u22A2", "\u22A3", "\u27F5", "\u27F6", "\u27F7", "\u27F8", "\u27F9", "\u27FA", "\u21A6", "\u22A8"], false, false), peg$c109 = /^[\u2211\u2140\u2A0A\u220F\u2210\u2A0B\u222B\u222C\u222D\u2A0C\u222E\u222F\u2230\u2231\u2A11\u2232\u2233\u2A0D\u2A0E\u2A0F\u2A15\u2A16\u2A17\u2A18\u2A19\u2A1A\u2A1B\u2A1C\u2A12\u2A13\u2A14\u22C0\u22C1\u22C2\u22C3\u2A03\u2A04\u2A05\u2A06\u2A00\u2A01\u2A02\u2A09\u2AFF]/, peg$c110 = peg$classExpectation(["\u2211", "\u2140", "\u2A0A", "\u220F", "\u2210", "\u2A0B", "\u222B", "\u222C", "\u222D", "\u2A0C", "\u222E", "\u222F", "\u2230", "\u2231", "\u2A11", "\u2232", "\u2233", "\u2A0D", "\u2A0E", "\u2A0F", "\u2A15", "\u2A16", "\u2A17", "\u2A18", "\u2A19", "\u2A1A", "\u2A1B", "\u2A1C", "\u2A12", "\u2A13", "\u2A14", "\u22C0", "\u22C1", "\u22C2", "\u22C3", "\u2A03", "\u2A04", "\u2A05", "\u2A06", "\u2A00", "\u2A01", "\u2A02", "\u2A09", "\u2AFF"], false, false), peg$c111 = "\u2592", peg$c112 = peg$literalExpectation("\u2592", false), peg$c113 = "\xA6", peg$c114 = peg$literalExpectation("\xA6", false), peg$c115 = "\u249E", peg$c116 = peg$literalExpectation("\u249E", false), peg$c117 = "/", peg$c118 = peg$literalExpectation("/", false), peg$c119 = "\u2044", peg$c120 = peg$literalExpectation("\u2044", false), peg$c121 = "\u2215", peg$c122 = peg$literalExpectation("\u2215", false), peg$c123 = "\u2298", peg$c124 = peg$literalExpectation("\u2298", false), peg$c125 = "\u25AD", peg$c126 = peg$literalExpectation("\u25AD", false), peg$c127 = "\u0304", peg$c128 = peg$literalExpectation("\u0304", false), peg$c129 = "\u2581", peg$c130 = peg$literalExpectation("\u2581", false), peg$c131 = "\u25A2", peg$c132 = peg$literalExpectation("\u25A2", false), peg$c133 = "\u25EF", peg$c134 = peg$literalExpectation("\u25EF", false), peg$c135 = "\u27CC", peg$c136 = peg$literalExpectation("\u27CC", false), peg$c137 = "\u20E7", peg$c138 = peg$literalExpectation("\u20E7", false), peg$c139 = "\u2B2D", peg$c140 = peg$literalExpectation("\u2B2D", false), peg$c141 = "\u2571", peg$c142 = peg$literalExpectation("\u2571", false), peg$c143 = "\u2572", peg$c144 = peg$literalExpectation("\u2572", false), peg$c145 = "\u2573", peg$c146 = peg$literalExpectation("\u2573", false), peg$c147 = "\u24D3", peg$c148 = peg$literalExpectation("\u24D3", false), peg$c149 = "#", peg$c150 = peg$literalExpectation("#", false), peg$c151 = "\u27E1", peg$c152 = peg$literalExpectation("\u27E1", false), peg$c153 = "\u2B04", peg$c154 = peg$literalExpectation("\u2B04", false), peg$c155 = "\u21F3", peg$c156 = peg$literalExpectation("\u21F3", false), peg$c157 = "\u2B0D", peg$c158 = peg$literalExpectation("\u2B0D", false), peg$c159 = "\u2B06", peg$c160 = peg$literalExpectation("\u2B06", false), peg$c161 = "\u2B07", peg$c162 = peg$literalExpectation("\u2B07", false), peg$c163 = "\u2B0C", peg$c164 = peg$literalExpectation("\u2B0C", false), peg$c165 = "\u25A1", peg$c166 = peg$literalExpectation("\u25A1", false), peg$c167 = "\u221A", peg$c168 = peg$literalExpectation("\u221A", false), peg$c169 = "\u221B", peg$c170 = peg$literalExpectation("\u221B", false), peg$c171 = "\u221C", peg$c172 = peg$literalExpectation("\u221C", false), peg$c173 = "\u24B6", peg$c174 = peg$literalExpectation("\u24B6", false), peg$c175 = "\u24BB", peg$c176 = peg$literalExpectation("\u24BB", false), peg$c177 = /^[_\^\u252C\u2534'\u2032\u2033\u2034\u2057!\u203C\u2080\u2081\u2082\u2083\u2084\u2085\u2086\u2087\u2088\u2089\u208A\u208B\u208C\u208D\u208E\u2090\u2091\u2095\u1D62\u2C7C\u2096\u2097\u2098\u2099\u2092\u209A\u1D63\u209B\u209C\u1D64\u1D65\u2093\u2070\xB9\xB2\xB3\u2074\u2075\u2076\u2077\u2078\u2079\u1D43\u1D47\u1D9C\u1D48\u1D49\u1DA0\u1D4D\u02B0\u2071\u02B2\u1D4F\u02E1\u1D50\u207F\u1D52\u1D56\u02B3\u02E2\u1D57\u1D58\u1D5B\u02B7\u02E3\u02B8\u1DBB\u207A\u207B\u207C\u207D\u207E]/, peg$c178 = peg$classExpectation(["_", "^", "\u252C", "\u2534", "'", "\u2032", "\u2033", "\u2034", "\u2057", "!", "\u203C", "\u2080", "\u2081", "\u2082", "\u2083", "\u2084", "\u2085", "\u2086", "\u2087", "\u2088", "\u2089", "\u208A", "\u208B", "\u208C", "\u208D", "\u208E", "\u2090", "\u2091", "\u2095", "\u1D62", "\u2C7C", "\u2096", "\u2097", "\u2098", "\u2099", "\u2092", "\u209A", "\u1D63", "\u209B", "\u209C", "\u1D64", "\u1D65", "\u2093", "\u2070", "\xB9", "\xB2", "\xB3", "\u2074", "\u2075", "\u2076", "\u2077", "\u2078", "\u2079", "\u1D43", "\u1D47", "\u1D9C", "\u1D48", "\u1D49", "\u1DA0", "\u1D4D", "\u02B0", "\u2071", "\u02B2", "\u1D4F", "\u02E1", "\u1D50", "\u207F", "\u1D52", "\u1D56", "\u02B3", "\u02E2", "\u1D57", "\u1D58", "\u1D5B", "\u02B7", "\u02E3", "\u02B8", "\u1DBB", "\u207A", "\u207B", "\u207C", "\u207D", "\u207E"], false, false), peg$c179 = "_", peg$c180 = peg$literalExpectation("_", false), peg$c181 = "^", peg$c182 = peg$literalExpectation("^", false), peg$c183 = /^[_\^)]/, peg$c184 = peg$classExpectation(["_", "^", ")"], false, false), peg$c185 = "\u252C", peg$c186 = peg$literalExpectation("\u252C", false), peg$c187 = "\u2534", peg$c188 = peg$literalExpectation("\u2534", false), peg$c189 = "\u2132", peg$c190 = peg$literalExpectation("\u2132", false), peg$c191 = "\u270E", peg$c192 = peg$literalExpectation("\u270E", false), peg$c193 = "\u2601", peg$c194 = peg$literalExpectation("\u2601", false), peg$c195 = "\u2AF7", peg$c196 = peg$literalExpectation("\u2AF7", false), peg$c197 = "\u2AF8", peg$c198 = peg$literalExpectation("\u2AF8", false), peg$c199 = "\uFFD7", peg$c200 = peg$literalExpectation("\uFFD7", false), peg$c201 = /^[\u2588\u249C\u249D\u24B8\u24D3\u24E3\u2341\u25A0@&([{\u27E8\u3016\u2308\u230A\u251C)}\u27E9\u3017\u2309\u230B\u2524|\u2502\u2223\u23DC\u23DD\u23DE\u23DF\u23E0\u23E1\u23B4\u23B5\xAF\u2211\u2140\u2A0A\u220F\u2210\u2A0B\u222B\u222C\u222D\u2A0C\u222E\u222F\u2230\u2231\u2A11\u2232\u2233\u2A0D\u2A0E\u2A0F\u2A15\u2A16\u2A17\u2A18\u2A19\u2A1A\u2A1B\u2A1C\u2A12\u2A13\u2A14\u22C0\u22C1\u22C2\u22C3\u2A03\u2A04\u2A05\u2A06\u2A00\u2A01\u2A02\u2A09\u2AFF\u2592\u2145\u2146\u2147\u2148\u2149\xA6\u249E\/\u2044\u2215\u2298\u25AD\u0304\u2581\u25A2\u25CB\u27CC\u20E7\u2B2D#\u27E1\u2B04\u21F3\u2B0D\u2B06\u2B07\u2B0C\u25A1\u221A\u221B\u221C_\^\u252C\u2534\u2132\u270E\u2601\u2AF7\u2AF8\uFFD7\u2571\u2572\u2573\u24B6\u24BB]/, peg$c202 = peg$classExpectation(["\u2588", "\u249C", "\u249D", "\u24B8", "\u24D3", "\u24E3", "\u2341", "\u25A0", "@", "&", "(", "[", "{", "\u27E8", "\u3016", "\u2308", "\u230A", "\u251C", ")", "}", "\u27E9", "\u3017", "\u2309", "\u230B", "\u2524", "|", "\u2502", "\u2223", "\u23DC", "\u23DD", "\u23DE", "\u23DF", "\u23E0", "\u23E1", "\u23B4", "\u23B5", "\xAF", "\u2211", "\u2140", "\u2A0A", "\u220F", "\u2210", "\u2A0B", "\u222B", "\u222C", "\u222D", "\u2A0C", "\u222E", "\u222F", "\u2230", "\u2231", "\u2A11", "\u2232", "\u2233", "\u2A0D", "\u2A0E", "\u2A0F", "\u2A15", "\u2A16", "\u2A17", "\u2A18", "\u2A19", "\u2A1A", "\u2A1B", "\u2A1C", "\u2A12", "\u2A13", "\u2A14", "\u22C0", "\u22C1", "\u22C2", "\u22C3", "\u2A03", "\u2A04", "\u2A05", "\u2A06", "\u2A00", "\u2A01", "\u2A02", "\u2A09", "\u2AFF", "\u2592", "\u2145", "\u2146", "\u2147", "\u2148", "\u2149", "\xA6", "\u249E", "/", "\u2044", "\u2215", "\u2298", "\u25AD", "\u0304", "\u2581", "\u25A2", "\u25CB", "\u27CC", "\u20E7", "\u2B2D", "#", "\u27E1", "\u2B04", "\u21F3", "\u2B0D", "\u2B06", "\u2B07", "\u2B0C", "\u25A1", "\u221A", "\u221B", "\u221C", "_", "^", "\u252C", "\u2534", "\u2132", "\u270E", "\u2601", "\u2AF7", "\u2AF8", "\uFFD7", "\u2571", "\u2572", "\u2573", "\u24B6", "\u24BB"], false, false), peg$c203 = function(ex) {
            return { expr: ex.map((e) => e[0]) };
          }, peg$c204 = "\u2007", peg$c205 = peg$literalExpectation("\u2007", false), peg$c206 = function() {
            return { operator: "\u2007" };
          }, peg$c207 = function(s) {
            return s;
          }, peg$c208 = ",  ", peg$c209 = peg$literalExpectation(",  ", false), peg$c210 = function() {
            return [{ operator: "," }, { spaces: { space: 9 } }];
          }, peg$c211 = " :", peg$c212 = peg$literalExpectation(" :", false), peg$c213 = function() {
            return { operator: "\u2236" };
          }, peg$c214 = function(e) {
            return e;
          }, peg$c215 = function(o) {
            return { operator: o };
          }, peg$c216 = "\u0338", peg$c217 = peg$literalExpectation("\u0338", false), peg$c218 = function(o) {
            return { negatedoperator: o };
          }, peg$c219 = '"', peg$c220 = peg$literalExpectation('"', false), peg$c221 = function(o) {
            return o[1];
          }, peg$c222 = "*", peg$c223 = peg$literalExpectation("*", false), peg$c224 = function() {
            return "\u2217";
          }, peg$c225 = "-+", peg$c226 = peg$literalExpectation("-+", false), peg$c227 = function() {
            return "\u2213";
          }, peg$c228 = function() {
            return "\u2212";
          }, peg$c229 = "+-", peg$c230 = peg$literalExpectation("+-", false), peg$c231 = function() {
            return "\xB1";
          }, peg$c232 = "<=", peg$c233 = peg$literalExpectation("<=", false), peg$c234 = function() {
            return "\u2264";
          }, peg$c235 = ">=", peg$c236 = peg$literalExpectation(">=", false), peg$c237 = function() {
            return "\u2265";
          }, peg$c238 = "~=", peg$c239 = peg$literalExpectation("~=", false), peg$c240 = function() {
            return "\u2245";
          }, peg$c241 = "~~", peg$c242 = peg$literalExpectation("~~", false), peg$c243 = function() {
            return "\u2248";
          }, peg$c244 = "::", peg$c245 = peg$literalExpectation("::", false), peg$c246 = function() {
            return "\u2237";
          }, peg$c247 = ":=", peg$c248 = peg$literalExpectation(":=", false), peg$c249 = function() {
            return "\u2254";
          }, peg$c250 = "<<", peg$c251 = peg$literalExpectation("<<", false), peg$c252 = function() {
            return "\u226A";
          }, peg$c253 = ">>", peg$c254 = peg$literalExpectation(">>", false), peg$c255 = function() {
            return "\u226B";
          }, peg$c256 = "->", peg$c257 = peg$literalExpectation("->", false), peg$c258 = function() {
            return "\u2192";
          }, peg$c259 = "!!", peg$c260 = peg$literalExpectation("!!", false), peg$c261 = function() {
            return "\u203C";
          }, peg$c262 = "...", peg$c263 = peg$literalExpectation("...", false), peg$c264 = function() {
            return "\u2026";
          }, peg$c265 = "\u22C5\u22C5\u22C5", peg$c266 = peg$literalExpectation("\u22C5\u22C5\u22C5", false), peg$c267 = function() {
            return "\u22EF";
          }, peg$c268 = function(o) {
            return o;
          }, peg$c269 = function(o) {
            return { opnary: o };
          }, peg$c270 = "\u2588(", peg$c271 = peg$literalExpectation("\u2588(", false), peg$c272 = ")", peg$c273 = peg$literalExpectation(")", false), peg$c274 = function(r) {
            return { array: r };
          }, peg$c275 = function(h, t) {
            return { arows: [h].concat(t.map((a) => a[1])) };
          }, peg$c276 = function(h, t) {
            return { arow: [h].concat(t.map((a) => a[3])) };
          }, peg$c277 = function() {
            return { atoms: { spaces: { space: 0 } } };
          }, peg$c278 = "\u25A0(", peg$c279 = peg$literalExpectation("\u25A0(", false), peg$c280 = function(r) {
            return { matrix: r };
          }, peg$c281 = "(", peg$c282 = peg$literalExpectation("(", false), peg$c283 = function(t, r) {
            return { bracketedMatrix: { type: t, content: { matrix: r } } };
          }, peg$c284 = function(h, t) {
            return { mrows: [h].concat(t.map((a) => a[1])) };
          }, peg$c285 = function(h, t) {
            return { mrow: [h].concat(t.map((a) => a[3])) };
          }, peg$c286 = "\xD7", peg$c287 = peg$literalExpectation("\xD7", false), peg$c288 = function(n, m, t) {
            return { specialMatrix: [n, m, t] };
          }, peg$c289 = function(t, n) {
            return { specialMatrix: [n, 0, t] };
          }, peg$c290 = function(o, m, s, a) {
            if (s == null) {
              s = { type: "subsup" };
            }
            s.base = { opnary: o };
            return { nary: { mask: m, limits: { script: s }, naryand: a } };
          }, peg$c291 = "\u27E1(", peg$c292 = peg$literalExpectation("\u27E1(", false), peg$c293 = function(m, e) {
            return { phantom: { mask: m, symbol: null, of: e } };
          }, peg$c294 = function(s, e) {
            return { phantom: { mask: null, symbol: s, of: e } };
          }, peg$c295 = function(s) {
            return { text: s };
          }, peg$c296 = function(s, e) {
            return { smash: { symbol: s, of: e } };
          }, peg$c297 = function(f) {
            return { unicodefraction: f };
          }, peg$c298 = function(r, t) {
            return nestRight2("fraction", r.map((a) => [a[0], a[2]]).concat([t]));
          }, peg$c299 = function(r, t) {
            return nestRight("atop", r.map((a) => a[0]).concat([t]));
          }, peg$c300 = function(r, t) {
            return { binom: { top: r, bottom: t } };
          }, peg$c301 = function(opa, op) {
            return [opa, { colored: { color: "#F01", of: { operator: op } } }];
          }, peg$c302 = "a", peg$c303 = peg$literalExpectation("a", false), peg$c304 = "sin", peg$c305 = peg$literalExpectation("sin", false), peg$c306 = "cos", peg$c307 = peg$literalExpectation("cos", false), peg$c308 = "tan", peg$c309 = peg$literalExpectation("tan", false), peg$c310 = "sec", peg$c311 = peg$literalExpectation("sec", false), peg$c312 = "csc", peg$c313 = peg$literalExpectation("csc", false), peg$c314 = "cot", peg$c315 = peg$literalExpectation("cot", false), peg$c316 = "h", peg$c317 = peg$literalExpectation("h", false), peg$c318 = "lim", peg$c319 = peg$literalExpectation("lim", false), peg$c320 = "log", peg$c321 = peg$literalExpectation("log", false), peg$c322 = "lg", peg$c323 = peg$literalExpectation("lg", false), peg$c324 = "\u2061", peg$c325 = peg$literalExpectation("\u2061", false), peg$c326 = function(f, s, o) {
            if (Array.isArray(f)) {
              f = f.join("");
            }
            var c = { chars: f, funct: true };
            s.base = { atoms: c };
            return { function: { f: { script: s }, of: o } };
          }, peg$c327 = function(f, l, o) {
            var c = { chars: f, funct: true };
            var s = { base: { atoms: c }, low: l, type: "abovebelow" };
            return { function: { f: { script: s }, of: o } };
          }, peg$c328 = function(e) {
            return e;
          }, peg$c329 = /^[_\^]/, peg$c330 = peg$classExpectation(["_", "^"], false, false), peg$c331 = function(b, o) {
            return [b, { colored: { color: "#F01", of: { operator: o } } }];
          }, peg$c332 = function(b, b1) {
            return [b, { operator: "_" }, b1, { colored: { color: "#F01", of: { operator: "^" } } }];
          }, peg$c333 = function(s) {
            s.type = "subsup";
            return s;
          }, peg$c334 = function(o, s) {
            s.base = o;
            s.type = "subsup";
            return { script: s };
          }, peg$c335 = function(b, p) {
            return { low: b.low, high: p.high };
          }, peg$c336 = function(p, b) {
            return { low: b.low, high: p.high };
          }, peg$c337 = function(o, s) {
            s.base = o;
            s.type = "subsup";
            return { script: s };
          }, peg$c338 = function(b) {
            return { low: b };
          }, peg$c339 = function(b) {
            var prevLow = b[0][1];
            for (let x of b.slice(1)) {
              prevLow = { script: { type: "subsup", base: prevLow, low: x[1] } };
            }
            return { low: prevLow };
          }, peg$c340 = function(p) {
            return { high: p };
          }, peg$c341 = function(p) {
            var prevHigh = p[0][1];
            for (let x of p.slice(1)) {
              prevHigh = { script: { type: "subsup", base: prevHigh, high: x[1] } };
            }
            return { high: prevHigh };
          }, peg$c342 = function(s, o) {
            s.base = o;
            s.type = "pre";
            if (s.hasOwnProperty("low")) {
              s.prelow = s.low;
              delete s.low;
            }
            if (s.hasOwnProperty("high")) {
              s.prehigh = s.high;
              delete s.high;
            }
            return { script: s };
          }, peg$c343 = function(s, o) {
            s.base = o;
            s.type = "pre";
            if (s.hasOwnProperty("low")) {
              s.prelow = s.low;
              delete s.low;
            }
            if (s.hasOwnProperty("high")) {
              s.prehigh = s.high;
              delete s.high;
            }
            return { script: s };
          }, peg$c344 = function(s, o) {
            s.base = o;
            s.type = "pre";
            if (s.hasOwnProperty("low")) {
              s.prelow = s.low;
              delete s.low;
            }
            if (s.hasOwnProperty("high")) {
              s.prehigh = s.high;
              delete s.high;
            }
            return { script: s };
          }, peg$c345 = function(s) {
            s.type = "abovebelow";
            return s;
          }, peg$c346 = function(o, s) {
            s.base = o;
            s.type = "abovebelow";
            return { script: s };
          }, peg$c347 = function(b, p) {
            return { low: b, high: p };
          }, peg$c348 = function(p, b) {
            return { low: b, high: p };
          }, peg$c349 = function(p) {
            return { high: p };
          }, peg$c350 = function(b) {
            return { low: b };
          }, peg$c351 = "|", peg$c352 = peg$literalExpectation("|", false), peg$c353 = function() {
            return { atoms: { chars: "|" } };
          }, peg$c354 = function(o, e) {
            return [o, e];
          }, peg$c355 = function(o) {
            return o;
          }, peg$c356 = function(o, s) {
            s.base = o;
            return { script: s };
          }, peg$c357 = "'", peg$c358 = peg$literalExpectation("'", false), peg$c359 = "\u2032", peg$c360 = peg$literalExpectation("\u2032", false), peg$c361 = "\u2033", peg$c362 = peg$literalExpectation("\u2033", false), peg$c363 = "\u2034", peg$c364 = peg$literalExpectation("\u2034", false), peg$c365 = "\u2057", peg$c366 = peg$literalExpectation("\u2057", false), peg$c367 = "\u203C", peg$c368 = peg$literalExpectation("\u203C", false), peg$c369 = "!", peg$c370 = peg$literalExpectation("!", false), peg$c371 = function() {
            return { atoms: { chars: "\u221E" } };
          }, peg$c372 = "\u25AD(", peg$c373 = peg$literalExpectation("\u25AD(", false), peg$c374 = function(m, o) {
            return { enclosed: { mask: m, symbol: null, of: o } };
          }, peg$c375 = function(e, o) {
            return { enclosed: { mask: null, symbol: e, of: o } };
          }, peg$c376 = function(e, o) {
            return { enclosed: { mask: null, symbol: e, of: o } };
          }, peg$c377 = function(e) {
            return { text: e };
          }, peg$c378 = "\u24E3(", peg$c379 = peg$literalExpectation("\u24E3(", false), peg$c380 = function(o) {
            return { text: o.map((v) => v[1]).join("") };
          }, peg$c381 = "\u2341", peg$c382 = peg$literalExpectation("\u2341", false), peg$c383 = "\u3017", peg$c384 = peg$literalExpectation("\u3017", false), peg$c385 = function(r, t) {
            return { fraction: { symbol: "/", of: [r, t] } };
          }, peg$c386 = "\u249D", peg$c387 = peg$literalExpectation("\u249D", false), peg$c388 = function(r, t) {
            return { binom: { top: r, bottom: t } };
          }, peg$c389 = function(e, o, m) {
            return { enclosed: { mask: m, symbol: e, of: o } };
          }, peg$c390 = function(m, o) {
            return { abstractbox: { mask: m, of: o } };
          }, peg$c391 = function(b, o) {
            return { hbrack: { bracket: b, of: o } };
          }, peg$c392 = "\u24D8(", peg$c393 = peg$literalExpectation("\u24D8(", false), peg$c394 = function(i, c) {
            return { intend: { op: "\u24D8", intent: i, content: c } };
          }, peg$c395 = "\u221A(", peg$c396 = peg$literalExpectation("\u221A(", false), peg$c397 = function(d, o) {
            return { root: { degree: d, of: o } };
          }, peg$c398 = "\u24AD", peg$c399 = peg$literalExpectation("\u24AD", false), peg$c400 = function(d, o) {
            return { root: { degree: d, of: o } };
          }, peg$c401 = function(o) {
            return { sqrt: o };
          }, peg$c402 = function(o) {
            return { root: { degree: { number: "3" }, of: o } };
          }, peg$c403 = function(o) {
            return { root: { degree: { number: "4" }, of: o } };
          }, peg$c404 = function(o) {
            return { colored: { color: "#F01", of: { operator: o } } };
          }, peg$c405 = function(f, s, o) {
            if (Array.isArray(f)) {
              f = f.join("");
              if (f.endsWith("\u2061")) {
                f = f.substring(0, f.length - 1);
              }
            }
            var c = { chars: f };
            c.funct = true;
            if (s) {
              s.base = { atoms: c };
              return { function: { f: { script: s }, of: o } };
            }
            return { function: { f: { atoms: c }, of: o } };
          }, peg$c406 = function(f, o) {
            if (Array.isArray(f)) {
              f = f.join("");
            }
            return { function: { f: { atoms: { chars: f } }, of: o } };
          }, peg$c407 = "arcsin", peg$c408 = peg$literalExpectation("arcsin", false), peg$c409 = "arcsec", peg$c410 = peg$literalExpectation("arcsec", false), peg$c411 = "arctan", peg$c412 = peg$literalExpectation("arctan", false), peg$c413 = "arccot", peg$c414 = peg$literalExpectation("arccot", false), peg$c415 = "arccos", peg$c416 = peg$literalExpectation("arccos", false), peg$c417 = "arccsc", peg$c418 = peg$literalExpectation("arccsc", false), peg$c419 = "arg", peg$c420 = peg$literalExpectation("arg", false), peg$c421 = "def", peg$c422 = peg$literalExpectation("def", false), peg$c423 = "deg", peg$c424 = peg$literalExpectation("deg", false), peg$c425 = "det", peg$c426 = peg$literalExpectation("det", false), peg$c427 = "dim", peg$c428 = peg$literalExpectation("dim", false), peg$c429 = "erf", peg$c430 = peg$literalExpectation("erf", false), peg$c431 = "exp", peg$c432 = peg$literalExpectation("exp", false), peg$c433 = "gcd", peg$c434 = peg$literalExpectation("gcd", false), peg$c435 = "ker", peg$c436 = peg$literalExpectation("ker", false), peg$c437 = "hom", peg$c438 = peg$literalExpectation("hom", false), peg$c439 = "Im", peg$c440 = peg$literalExpectation("Im", false), peg$c441 = "inf", peg$c442 = peg$literalExpectation("inf", false), peg$c443 = "ln", peg$c444 = peg$literalExpectation("ln", false), peg$c445 = "max", peg$c446 = peg$literalExpectation("max", false), peg$c447 = "min", peg$c448 = peg$literalExpectation("min", false), peg$c449 = "mod", peg$c450 = peg$literalExpectation("mod", false), peg$c451 = "Pr", peg$c452 = peg$literalExpectation("Pr", false), peg$c453 = "Re", peg$c454 = peg$literalExpectation("Re", false), peg$c455 = "sup", peg$c456 = peg$literalExpectation("sup", false), peg$c457 = "tg", peg$c458 = peg$literalExpectation("tg", false), peg$c459 = "lcm", peg$c460 = peg$literalExpectation("lcm", false), peg$c461 = "lub", peg$c462 = peg$literalExpectation("lub", false), peg$c463 = "glb", peg$c464 = peg$literalExpectation("glb", false), peg$c465 = "lim\xA0inf", peg$c466 = peg$literalExpectation("lim\xA0inf", false), peg$c467 = "lim\xA0sup", peg$c468 = peg$literalExpectation("lim\xA0sup", false), peg$c469 = '\\"', peg$c470 = peg$literalExpectation('\\"', false), peg$c471 = function(c) {
            return { text: c.map((v) => v[1]).join("") };
          }, peg$c472 = /^[A-D]/, peg$c473 = peg$classExpectation([["A", "D"]], false, false), peg$c474 = function(s, o) {
            return { sizeoverride: { size: s, of: o } };
          }, peg$c475 = function(c, o) {
            return { colored: { color: c, of: o } };
          }, peg$c476 = function(c, o) {
            return { bgcolored: { color: c, of: o } };
          }, peg$c477 = function(co) {
            return co.map((c) => c[1]).join("");
          }, peg$c478 = "\\", peg$c479 = peg$literalExpectation("\\", false), peg$c480 = function(c) {
            return { comment: c.map((v) => v[1]).join("") };
          }, peg$c481 = "\\)", peg$c482 = peg$literalExpectation("\\)", false), peg$c483 = function(t) {
            return { tt: t.map((v) => v[1]).join("") };
          }, peg$c484 = function(e, p) {
            return { primed: { base: e, primes: p.reduce((a, b) => a + b, 0) } };
          }, peg$c485 = function(o) {
            return { opnary: o };
          }, peg$c486 = function() {
            return 1;
          }, peg$c487 = function() {
            return 2;
          }, peg$c488 = function() {
            return 3;
          }, peg$c489 = function() {
            return 4;
          }, peg$c490 = function(e) {
            return { factorial: { factorial: e } };
          }, peg$c491 = function(e) {
            return { factorial: e };
          }, peg$c492 = "\u24D0", peg$c493 = peg$literalExpectation("\u24D0", false), peg$c494 = function(a, c) {
            return { intend: { op: "\u24D0", intent: { text: a.join("") }, content: c } };
          }, peg$c495 = "\u24D0(", peg$c496 = peg$literalExpectation("\u24D0(", false), peg$c497 = function(a, c) {
            return { intend: { op: "\u24D0", intent: { text: a.join("") }, content: c } };
          }, peg$c498 = "\xA0", peg$c499 = peg$literalExpectation("\xA0", false), peg$c500 = function(c) {
            return { operator: "\\" + c };
          }, peg$c501 = function(as) {
            function k(obj) {
              return Object.keys(obj)[0];
            }
            function v(obj) {
              return Object.values(obj)[0];
            }
            var atoms = [];
            var curChars = "";
            for (var a of as) {
              if (k(a) == "char") {
                curChars += v(a);
              } else {
                if (curChars != "") {
                  atoms.push({ chars: curChars });
                  curChars = "";
                }
                atoms.push(a);
              }
            }
            if (curChars != "") {
              atoms.push({ chars: curChars });
            }
            return { atoms };
          }, peg$c502 = function(c) {
            return { char: c };
          }, peg$c503 = function(b, d) {
            return { diacriticized: { base: b, diacritics: d } };
          }, peg$c504 = function(c) {
            return { chars: c };
          }, peg$c505 = function(n) {
            return { number: n };
          }, peg$c506 = function(e) {
            return e;
          }, peg$c507 = function(d) {
            return d;
          }, peg$c508 = function(s) {
            return { spaces: s };
          }, peg$c509 = "\u200B", peg$c510 = peg$literalExpectation("\u200B", false), peg$c511 = function() {
            return { space: 0 };
          }, peg$c512 = "\u200A", peg$c513 = peg$literalExpectation("\u200A", false), peg$c514 = function() {
            return { space: 1 };
          }, peg$c515 = function() {
            return { space: 2 };
          }, peg$c516 = "\u2009", peg$c517 = peg$literalExpectation("\u2009", false), peg$c518 = function() {
            return { space: 3 };
          }, peg$c519 = "\u205F", peg$c520 = peg$literalExpectation("\u205F", false), peg$c521 = function() {
            return { space: 4 };
          }, peg$c522 = "\u2005", peg$c523 = peg$literalExpectation("\u2005", false), peg$c524 = function() {
            return { space: 5 };
          }, peg$c525 = "\u2004", peg$c526 = peg$literalExpectation("\u2004", false), peg$c527 = function() {
            return { space: 6 };
          }, peg$c528 = function() {
            return { space: 7 };
          }, peg$c529 = "\u2002", peg$c530 = peg$literalExpectation("\u2002", false), peg$c531 = function() {
            return { space: 9 };
          }, peg$c532 = "\u2003", peg$c533 = peg$literalExpectation("\u2003", false), peg$c534 = function() {
            return { space: 18 };
          }, peg$c535 = function() {
            return { space: "space" };
          }, peg$c536 = function(o, b) {
            return { number: o + b };
          }, peg$c537 = function(a, o, b) {
            return { number: a + o + b };
          }, peg$c538 = function(a) {
            return { number: a };
          }, peg$c539 = function(n) {
            return n.join("");
          }, peg$c540 = "||", peg$c541 = peg$literalExpectation("||", false), peg$c542 = "\u2016", peg$c543 = peg$literalExpectation("\u2016", false), peg$c544 = function(e) {
            return { bracketed: { open: "\u2016", close: "\u2016", content: e } };
          }, peg$c545 = function(e) {
            return { bracketed: { open: "|", close: "|", content: e } };
          }, peg$c546 = function(e, cl) {
            return { bracketed: { open: "|", close: cl, content: e } };
          }, peg$c547 = function(e) {
            return getBracketedInterval("(", e, "]");
          }, peg$c548 = "[", peg$c549 = peg$literalExpectation("[", false), peg$c550 = function(e) {
            return getBracketedInterval("[", e, ")");
          }, peg$c551 = function(op, e, cl) {
            return getBracketedInterval(op, e, cl);
          }, peg$c552 = function(e, f) {
            return { bracketed: { open: "(", close: ")", content: { separated: { separator: "\u2502", of: [e, f] } } } };
          }, peg$c553 = function(op, cl) {
            return { bracketed: { open: op, close: cl, content: { atoms: { spaces: { space: 0 } } } } };
          }, peg$c554 = function(op, e, cl) {
            return { bracketed: { open: op, close: cl, content: e } };
          }, peg$c555 = "\u24B8(", peg$c556 = peg$literalExpectation("\u24B8(", false), peg$c557 = function(r) {
            return { bracketed: { open: "{", close: "", intent: ":cases", content: { array: r } } };
          }, peg$c558 = "\u24B8\u3016", peg$c559 = peg$literalExpectation("\u24B8\u3016", false), peg$c560 = function(op) {
            return { colored: { color: "#F01", of: { operator: op } } };
          }, peg$c561 = "\u3016", peg$c562 = peg$literalExpectation("\u3016", false), peg$c563 = function() {
            return "";
          }, peg$c564 = function(op) {
            return op;
          }, peg$c565 = "\u251C", peg$c566 = peg$literalExpectation("\u251C", false), peg$c567 = function(m, op) {
            return { bracket: op, size: m };
          }, peg$c568 = function(cl) {
            return cl;
          }, peg$c569 = "| ", peg$c570 = peg$literalExpectation("| ", false), peg$c571 = function() {
            return "|";
          }, peg$c572 = "|| ", peg$c573 = peg$literalExpectation("|| ", false), peg$c574 = "\u2016 ", peg$c575 = peg$literalExpectation("\u2016 ", false), peg$c576 = function() {
            return "\u2016";
          }, peg$c577 = "\u2524", peg$c578 = peg$literalExpectation("\u2524", false), peg$c579 = function(m, cl) {
            return { bracket: cl, size: m };
          }, peg$c580 = "\u2502", peg$c581 = peg$literalExpectation("\u2502", false), peg$c582 = "\u2223", peg$c583 = peg$literalExpectation("\u2223", false), peg$c584 = function(r, t) {
            return { separated: { separator: "\u2502", of: r.map((a) => a[0]).concat([t]) } };
          }, peg$c585 = function(r, t) {
            return { separated: { separator: "\u2223", of: r.map((a) => a[0]).concat([t]) } };
          }, peg$c586 = function(o, e) {
            return { bracketed: { open: "|", close: "|", intent: o, content: e } };
          }, peg$c587 = function(o, a) {
            return { bracketed: { open: "|", close: "|", intent: o, content: a } };
          }, peg$currPos = 0, peg$savedPos = 0, peg$posDetailsCache = [{ line: 1, column: 1 }], peg$maxFailPos = 0, peg$maxFailExpected = [], peg$silentFails = 0, peg$resultsCache = {}, peg$result;
          if ("startRule" in options) {
            if (!(options.startRule in peg$startRuleFunctions)) {
              throw new Error(`Can't start parsing from rule "` + options.startRule + '".');
            }
            peg$startRuleFunction = peg$startRuleFunctions[options.startRule];
          }
          function text() {
            return input.substring(peg$savedPos, peg$currPos);
          }
          function location() {
            return peg$computeLocation(peg$savedPos, peg$currPos);
          }
          function expected(description, location2) {
            location2 = location2 !== void 0 ? location2 : peg$computeLocation(peg$savedPos, peg$currPos);
            throw peg$buildStructuredError(
              [peg$otherExpectation(description)],
              input.substring(peg$savedPos, peg$currPos),
              location2
            );
          }
          function error(message, location2) {
            location2 = location2 !== void 0 ? location2 : peg$computeLocation(peg$savedPos, peg$currPos);
            throw peg$buildSimpleError(message, location2);
          }
          function peg$literalExpectation(text2, ignoreCase) {
            return { type: "literal", text: text2, ignoreCase };
          }
          function peg$classExpectation(parts, inverted, ignoreCase) {
            return { type: "class", parts, inverted, ignoreCase };
          }
          function peg$anyExpectation() {
            return { type: "any" };
          }
          function peg$endExpectation() {
            return { type: "end" };
          }
          function peg$otherExpectation(description) {
            return { type: "other", description };
          }
          function peg$computePosDetails(pos) {
            var details = peg$posDetailsCache[pos], p;
            if (details) {
              return details;
            } else {
              p = pos - 1;
              while (!peg$posDetailsCache[p]) {
                p--;
              }
              details = peg$posDetailsCache[p];
              details = {
                line: details.line,
                column: details.column
              };
              while (p < pos) {
                if (input.charCodeAt(p) === 10) {
                  details.line++;
                  details.column = 1;
                } else {
                  details.column++;
                }
                p++;
              }
              peg$posDetailsCache[pos] = details;
              return details;
            }
          }
          function peg$computeLocation(startPos, endPos) {
            var startPosDetails = peg$computePosDetails(startPos), endPosDetails = peg$computePosDetails(endPos);
            return {
              start: {
                offset: startPos,
                line: startPosDetails.line,
                column: startPosDetails.column
              },
              end: {
                offset: endPos,
                line: endPosDetails.line,
                column: endPosDetails.column
              }
            };
          }
          function peg$fail(expected2) {
            if (peg$currPos < peg$maxFailPos) {
              return;
            }
            if (peg$currPos > peg$maxFailPos) {
              peg$maxFailPos = peg$currPos;
              peg$maxFailExpected = [];
            }
            peg$maxFailExpected.push(expected2);
          }
          function peg$buildSimpleError(message, location2) {
            return new peg$SyntaxError(message, null, null, location2);
          }
          function peg$buildStructuredError(expected2, found, location2) {
            return new peg$SyntaxError(
              peg$SyntaxError.buildMessage(expected2, found),
              expected2,
              found,
              location2
            );
          }
          function peg$parseunicodemath() {
            var s0, s1, s2, s3, s4, s5;
            var key = peg$currPos * 151 + 0, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = [];
            if (input.charCodeAt(peg$currPos) === 10) {
              s2 = peg$c0;
              peg$currPos++;
            } else {
              s2 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c1);
              }
            }
            while (s2 !== peg$FAILED) {
              s1.push(s2);
              if (input.charCodeAt(peg$currPos) === 10) {
                s2 = peg$c0;
                peg$currPos++;
              } else {
                s2 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c1);
                }
              }
            }
            if (s1 !== peg$FAILED) {
              s2 = [];
              s3 = peg$currPos;
              s4 = peg$parseexp();
              if (s4 !== peg$FAILED) {
                s5 = peg$parsenewlines();
                if (s5 !== peg$FAILED) {
                  s4 = [s4, s5];
                  s3 = s4;
                } else {
                  peg$currPos = s3;
                  s3 = peg$FAILED;
                }
              } else {
                peg$currPos = s3;
                s3 = peg$FAILED;
              }
              while (s3 !== peg$FAILED) {
                s2.push(s3);
                s3 = peg$currPos;
                s4 = peg$parseexp();
                if (s4 !== peg$FAILED) {
                  s5 = peg$parsenewlines();
                  if (s5 !== peg$FAILED) {
                    s4 = [s4, s5];
                    s3 = s4;
                  } else {
                    peg$currPos = s3;
                    s3 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s3;
                  s3 = peg$FAILED;
                }
              }
              if (s2 !== peg$FAILED) {
                s3 = peg$parseeqnumber();
                if (s3 === peg$FAILED) {
                  s3 = null;
                }
                if (s3 !== peg$FAILED) {
                  s4 = [];
                  if (input.charCodeAt(peg$currPos) === 10) {
                    s5 = peg$c0;
                    peg$currPos++;
                  } else {
                    s5 = peg$FAILED;
                    if (peg$silentFails === 0) {
                      peg$fail(peg$c1);
                    }
                  }
                  while (s5 !== peg$FAILED) {
                    s4.push(s5);
                    if (input.charCodeAt(peg$currPos) === 10) {
                      s5 = peg$c0;
                      peg$currPos++;
                    } else {
                      s5 = peg$FAILED;
                      if (peg$silentFails === 0) {
                        peg$fail(peg$c1);
                      }
                    }
                  }
                  if (s4 !== peg$FAILED) {
                    peg$savedPos = s0;
                    s1 = peg$c2(s2, s3);
                    s0 = s1;
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsenewlines() {
            var s0, s1, s2;
            var key = peg$currPos * 151 + 1, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = [];
            if (input.charCodeAt(peg$currPos) === 10) {
              s2 = peg$c0;
              peg$currPos++;
            } else {
              s2 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c1);
              }
            }
            while (s2 !== peg$FAILED) {
              s1.push(s2);
              if (input.charCodeAt(peg$currPos) === 10) {
                s2 = peg$c0;
                peg$currPos++;
              } else {
                s2 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c1);
                }
              }
            }
            if (s1 !== peg$FAILED) {
              peg$savedPos = s0;
              s1 = peg$c3(s1);
            }
            s0 = s1;
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseeqnumber() {
            var s0, s1, s2, s3, s4, s5;
            var key = peg$currPos * 151 + 2, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parseopEqNumber();
            if (s1 !== peg$FAILED) {
              s2 = [];
              s3 = peg$currPos;
              s4 = peg$currPos;
              peg$silentFails++;
              if (input.charCodeAt(peg$currPos) === 10) {
                s5 = peg$c0;
                peg$currPos++;
              } else {
                s5 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c1);
                }
              }
              peg$silentFails--;
              if (s5 === peg$FAILED) {
                s4 = void 0;
              } else {
                peg$currPos = s4;
                s4 = peg$FAILED;
              }
              if (s4 !== peg$FAILED) {
                s5 = peg$parsechar();
                if (s5 !== peg$FAILED) {
                  s4 = [s4, s5];
                  s3 = s4;
                } else {
                  peg$currPos = s3;
                  s3 = peg$FAILED;
                }
              } else {
                peg$currPos = s3;
                s3 = peg$FAILED;
              }
              if (s3 !== peg$FAILED) {
                while (s3 !== peg$FAILED) {
                  s2.push(s3);
                  s3 = peg$currPos;
                  s4 = peg$currPos;
                  peg$silentFails++;
                  if (input.charCodeAt(peg$currPos) === 10) {
                    s5 = peg$c0;
                    peg$currPos++;
                  } else {
                    s5 = peg$FAILED;
                    if (peg$silentFails === 0) {
                      peg$fail(peg$c1);
                    }
                  }
                  peg$silentFails--;
                  if (s5 === peg$FAILED) {
                    s4 = void 0;
                  } else {
                    peg$currPos = s4;
                    s4 = peg$FAILED;
                  }
                  if (s4 !== peg$FAILED) {
                    s5 = peg$parsechar();
                    if (s5 !== peg$FAILED) {
                      s4 = [s4, s5];
                      s3 = s4;
                    } else {
                      peg$currPos = s3;
                      s3 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s3;
                    s3 = peg$FAILED;
                  }
                }
              } else {
                s2 = peg$FAILED;
              }
              if (s2 !== peg$FAILED) {
                peg$savedPos = s0;
                s1 = peg$c4(s2);
                s0 = s1;
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsebitmask() {
            var s0, s1, s2;
            var key = peg$currPos * 151 + 3, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = [];
            if (peg$c5.test(input.charAt(peg$currPos))) {
              s2 = input.charAt(peg$currPos);
              peg$currPos++;
            } else {
              s2 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c6);
              }
            }
            if (s2 !== peg$FAILED) {
              while (s2 !== peg$FAILED) {
                s1.push(s2);
                if (peg$c5.test(input.charAt(peg$currPos))) {
                  s2 = input.charAt(peg$currPos);
                  peg$currPos++;
                } else {
                  s2 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c6);
                  }
                }
              }
            } else {
              s1 = peg$FAILED;
            }
            if (s1 !== peg$FAILED) {
              peg$savedPos = s0;
              s1 = peg$c7(s1);
            }
            s0 = s1;
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parse_() {
            var s0;
            var key = peg$currPos * 151 + 4, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (input.charCodeAt(peg$currPos) === 32) {
              s0 = peg$c8;
              peg$currPos++;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c9);
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parse__() {
            var s0, s1, s2;
            var key = peg$currPos * 151 + 5, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = [];
            s2 = peg$parse_();
            if (s2 !== peg$FAILED) {
              while (s2 !== peg$FAILED) {
                s1.push(s2);
                s2 = peg$parse_();
              }
            } else {
              s1 = peg$FAILED;
            }
            if (s1 !== peg$FAILED) {
              peg$savedPos = s0;
              s1 = peg$c10(s1);
            }
            s0 = s1;
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsenUnicodeSub() {
            var s0, s1, s2, s3;
            var key = peg$currPos * 151 + 6, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            if (peg$c11.test(input.charAt(peg$currPos))) {
              s1 = input.charAt(peg$currPos);
              peg$currPos++;
            } else {
              s1 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c12);
              }
            }
            if (s1 === peg$FAILED) {
              s1 = null;
            }
            if (s1 !== peg$FAILED) {
              s2 = [];
              if (peg$c13.test(input.charAt(peg$currPos))) {
                s3 = input.charAt(peg$currPos);
                peg$currPos++;
              } else {
                s3 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c14);
                }
              }
              if (s3 !== peg$FAILED) {
                while (s3 !== peg$FAILED) {
                  s2.push(s3);
                  if (peg$c13.test(input.charAt(peg$currPos))) {
                    s3 = input.charAt(peg$currPos);
                    peg$currPos++;
                  } else {
                    s3 = peg$FAILED;
                    if (peg$silentFails === 0) {
                      peg$fail(peg$c14);
                    }
                  }
                }
              } else {
                s2 = peg$FAILED;
              }
              if (s2 !== peg$FAILED) {
                peg$savedPos = s0;
                s1 = peg$c15(s1, s2);
                s0 = s1;
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseatomsUnicodeSub() {
            var s0, s1, s2;
            var key = peg$currPos * 151 + 7, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = [];
            if (peg$c16.test(input.charAt(peg$currPos))) {
              s2 = input.charAt(peg$currPos);
              peg$currPos++;
            } else {
              s2 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c17);
              }
            }
            if (s2 !== peg$FAILED) {
              while (s2 !== peg$FAILED) {
                s1.push(s2);
                if (peg$c16.test(input.charAt(peg$currPos))) {
                  s2 = input.charAt(peg$currPos);
                  peg$currPos++;
                } else {
                  s2 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c17);
                  }
                }
              }
            } else {
              s1 = peg$FAILED;
            }
            if (s1 !== peg$FAILED) {
              peg$savedPos = s0;
              s1 = peg$c18(s1);
            }
            s0 = s1;
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseopUnicodeSub() {
            var s0, s1;
            var key = peg$currPos * 151 + 8, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            if (input.substr(peg$currPos, 2) === peg$c19) {
              s1 = peg$c19;
              peg$currPos += 2;
            } else {
              s1 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c20);
              }
            }
            if (s1 !== peg$FAILED) {
              peg$savedPos = s0;
              s1 = peg$c21(s1);
            }
            s0 = s1;
            if (s0 === peg$FAILED) {
              s0 = peg$currPos;
              if (input.substr(peg$currPos, 2) === peg$c22) {
                s1 = peg$c22;
                peg$currPos += 2;
              } else {
                s1 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c23);
                }
              }
              if (s1 !== peg$FAILED) {
                peg$savedPos = s0;
                s1 = peg$c24(s1);
              }
              s0 = s1;
              if (s0 === peg$FAILED) {
                s0 = peg$currPos;
                if (peg$c25.test(input.charAt(peg$currPos))) {
                  s1 = input.charAt(peg$currPos);
                  peg$currPos++;
                } else {
                  s1 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c26);
                  }
                }
                if (s1 !== peg$FAILED) {
                  peg$savedPos = s0;
                  s1 = peg$c27(s1);
                }
                s0 = s1;
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsefactorUnicodeSub() {
            var s0, s1, s2, s3;
            var key = peg$currPos * 151 + 9, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$parseatomsUnicodeSub();
            if (s0 === peg$FAILED) {
              s0 = peg$parsenUnicodeSub();
              if (s0 === peg$FAILED) {
                s0 = peg$currPos;
                if (input.charCodeAt(peg$currPos) === 8333) {
                  s1 = peg$c28;
                  peg$currPos++;
                } else {
                  s1 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c29);
                  }
                }
                if (s1 !== peg$FAILED) {
                  s2 = peg$parseunicodeSub();
                  if (s2 !== peg$FAILED) {
                    if (input.charCodeAt(peg$currPos) === 8334) {
                      s3 = peg$c30;
                      peg$currPos++;
                    } else {
                      s3 = peg$FAILED;
                      if (peg$silentFails === 0) {
                        peg$fail(peg$c31);
                      }
                    }
                    if (s3 !== peg$FAILED) {
                      peg$savedPos = s0;
                      s1 = peg$c32(s2);
                      s0 = s1;
                    } else {
                      peg$currPos = s0;
                      s0 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseelementUnicodeSub() {
            var s0, s1;
            var key = peg$currPos * 151 + 10, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = [];
            s1 = peg$parsefactorUnicodeSub();
            if (s1 !== peg$FAILED) {
              while (s1 !== peg$FAILED) {
                s0.push(s1);
                s1 = peg$parsefactorUnicodeSub();
              }
            } else {
              s0 = peg$FAILED;
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseunicodeSub() {
            var s0, s1, s2;
            var key = peg$currPos * 151 + 11, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = [];
            s2 = peg$parseelementUnicodeSub();
            if (s2 === peg$FAILED) {
              s2 = peg$parseopUnicodeSub();
            }
            if (s2 !== peg$FAILED) {
              while (s2 !== peg$FAILED) {
                s1.push(s2);
                s2 = peg$parseelementUnicodeSub();
                if (s2 === peg$FAILED) {
                  s2 = peg$parseopUnicodeSub();
                }
              }
            } else {
              s1 = peg$FAILED;
            }
            if (s1 !== peg$FAILED) {
              peg$savedPos = s0;
              s1 = peg$c33(s1);
            }
            s0 = s1;
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsenUnicodeSup() {
            var s0, s1, s2, s3;
            var key = peg$currPos * 151 + 12, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            if (peg$c34.test(input.charAt(peg$currPos))) {
              s1 = input.charAt(peg$currPos);
              peg$currPos++;
            } else {
              s1 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c35);
              }
            }
            if (s1 === peg$FAILED) {
              s1 = null;
            }
            if (s1 !== peg$FAILED) {
              s2 = [];
              if (peg$c36.test(input.charAt(peg$currPos))) {
                s3 = input.charAt(peg$currPos);
                peg$currPos++;
              } else {
                s3 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c37);
                }
              }
              if (s3 !== peg$FAILED) {
                while (s3 !== peg$FAILED) {
                  s2.push(s3);
                  if (peg$c36.test(input.charAt(peg$currPos))) {
                    s3 = input.charAt(peg$currPos);
                    peg$currPos++;
                  } else {
                    s3 = peg$FAILED;
                    if (peg$silentFails === 0) {
                      peg$fail(peg$c37);
                    }
                  }
                }
              } else {
                s2 = peg$FAILED;
              }
              if (s2 !== peg$FAILED) {
                peg$savedPos = s0;
                s1 = peg$c38(s1, s2);
                s0 = s1;
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseatomsUnicodeSup() {
            var s0, s1, s2;
            var key = peg$currPos * 151 + 13, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = [];
            if (peg$c39.test(input.charAt(peg$currPos))) {
              s2 = input.charAt(peg$currPos);
              peg$currPos++;
            } else {
              s2 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c40);
              }
            }
            if (s2 !== peg$FAILED) {
              while (s2 !== peg$FAILED) {
                s1.push(s2);
                if (peg$c39.test(input.charAt(peg$currPos))) {
                  s2 = input.charAt(peg$currPos);
                  peg$currPos++;
                } else {
                  s2 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c40);
                  }
                }
              }
            } else {
              s1 = peg$FAILED;
            }
            if (s1 !== peg$FAILED) {
              peg$savedPos = s0;
              s1 = peg$c41(s1);
            }
            s0 = s1;
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseopUnicodeSup() {
            var s0, s1;
            var key = peg$currPos * 151 + 14, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            if (input.substr(peg$currPos, 2) === peg$c42) {
              s1 = peg$c42;
              peg$currPos += 2;
            } else {
              s1 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c43);
              }
            }
            if (s1 !== peg$FAILED) {
              peg$savedPos = s0;
              s1 = peg$c21(s1);
            }
            s0 = s1;
            if (s0 === peg$FAILED) {
              s0 = peg$currPos;
              if (input.substr(peg$currPos, 2) === peg$c44) {
                s1 = peg$c44;
                peg$currPos += 2;
              } else {
                s1 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c45);
                }
              }
              if (s1 !== peg$FAILED) {
                peg$savedPos = s0;
                s1 = peg$c24(s1);
              }
              s0 = s1;
              if (s0 === peg$FAILED) {
                s0 = peg$currPos;
                if (peg$c46.test(input.charAt(peg$currPos))) {
                  s1 = input.charAt(peg$currPos);
                  peg$currPos++;
                } else {
                  s1 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c47);
                  }
                }
                if (s1 !== peg$FAILED) {
                  peg$savedPos = s0;
                  s1 = peg$c48(s1);
                }
                s0 = s1;
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsefactorUnicodeSup() {
            var s0, s1, s2, s3;
            var key = peg$currPos * 151 + 15, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$parseatomsUnicodeSup();
            if (s0 === peg$FAILED) {
              s0 = peg$parsenUnicodeSup();
              if (s0 === peg$FAILED) {
                s0 = peg$currPos;
                if (input.charCodeAt(peg$currPos) === 8317) {
                  s1 = peg$c49;
                  peg$currPos++;
                } else {
                  s1 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c50);
                  }
                }
                if (s1 !== peg$FAILED) {
                  s2 = peg$parseunicodeSup();
                  if (s2 !== peg$FAILED) {
                    if (input.charCodeAt(peg$currPos) === 8318) {
                      s3 = peg$c51;
                      peg$currPos++;
                    } else {
                      s3 = peg$FAILED;
                      if (peg$silentFails === 0) {
                        peg$fail(peg$c52);
                      }
                    }
                    if (s3 !== peg$FAILED) {
                      peg$savedPos = s0;
                      s1 = peg$c32(s2);
                      s0 = s1;
                    } else {
                      peg$currPos = s0;
                      s0 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseelementUnicodeSup() {
            var s0, s1;
            var key = peg$currPos * 151 + 16, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = [];
            s1 = peg$parsefactorUnicodeSup();
            if (s1 !== peg$FAILED) {
              while (s1 !== peg$FAILED) {
                s0.push(s1);
                s1 = peg$parsefactorUnicodeSup();
              }
            } else {
              s0 = peg$FAILED;
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseunicodeSup() {
            var s0, s1, s2;
            var key = peg$currPos * 151 + 17, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = [];
            s2 = peg$parseelementUnicodeSup();
            if (s2 === peg$FAILED) {
              s2 = peg$parseopUnicodeSup();
            }
            if (s2 !== peg$FAILED) {
              while (s2 !== peg$FAILED) {
                s1.push(s2);
                s2 = peg$parseelementUnicodeSup();
                if (s2 === peg$FAILED) {
                  s2 = peg$parseopUnicodeSup();
                }
              }
            } else {
              s1 = peg$FAILED;
            }
            if (s1 !== peg$FAILED) {
              peg$savedPos = s0;
              s1 = peg$c33(s1);
            }
            s0 = s1;
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parse\u03B5() {
            var s0;
            var key = peg$currPos * 151 + 18, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$c53;
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsechar() {
            var s0;
            var key = peg$currPos * 151 + 19, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (input.length > peg$currPos) {
              s0 = input.charAt(peg$currPos);
              peg$currPos++;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c54);
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsenASCII() {
            var s0;
            var key = peg$currPos * 151 + 20, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (peg$c5.test(input.charAt(peg$currPos))) {
              s0 = input.charAt(peg$currPos);
              peg$currPos++;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c6);
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsenn() {
            var s0;
            var key = peg$currPos * 151 + 21, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$parsenASCII();
            if (s0 === peg$FAILED) {
              if (peg$c55.test(input.charAt(peg$currPos))) {
                s0 = input.charAt(peg$currPos);
                peg$currPos++;
              } else {
                s0 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c56);
                }
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parse\u03B1ASCII() {
            var s0;
            var key = peg$currPos * 151 + 22, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (peg$c57.test(input.charAt(peg$currPos))) {
              s0 = input.charAt(peg$currPos);
              peg$currPos++;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c58);
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parse\u03B1nMath() {
            var s0;
            var key = peg$currPos * 151 + 23, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (peg$c59.test(input.charAt(peg$currPos))) {
              s0 = input.charAt(peg$currPos);
              peg$currPos++;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c60);
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseemoji() {
            var s0;
            var key = peg$currPos * 151 + 24, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (peg$c61.test(input.charAt(peg$currPos))) {
              s0 = input.charAt(peg$currPos);
              peg$currPos++;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c62);
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parse\u03B1nOther() {
            var s0;
            var key = peg$currPos * 151 + 25, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$parse\u03B1ASCII();
            if (s0 === peg$FAILED) {
              if (peg$c63.test(input.charAt(peg$currPos))) {
                s0 = input.charAt(peg$currPos);
                peg$currPos++;
              } else {
                s0 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c64);
                }
              }
              if (s0 === peg$FAILED) {
                if (peg$c65.test(input.charAt(peg$currPos))) {
                  s0 = input.charAt(peg$currPos);
                  peg$currPos++;
                } else {
                  s0 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c66);
                  }
                }
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parse\u03B1n() {
            var s0;
            var key = peg$currPos * 151 + 26, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$parse\u03B1nMath();
            if (s0 === peg$FAILED) {
              if (peg$c67.test(input.charAt(peg$currPos))) {
                s0 = input.charAt(peg$currPos);
                peg$currPos++;
              } else {
                s0 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c68);
                }
              }
              if (s0 === peg$FAILED) {
                s0 = peg$parse\u03B1nOther();
                if (s0 === peg$FAILED) {
                  s0 = peg$parseemoji();
                }
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsediacritic() {
            var s0;
            var key = peg$currPos * 151 + 27, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (peg$c69.test(input.charAt(peg$currPos))) {
              s0 = input.charAt(peg$currPos);
              peg$currPos++;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c70);
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parse\u03B1nOrNumber() {
            var s0, s1, s2, s3;
            var key = peg$currPos * 151 + 28, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            if (input.charCodeAt(peg$currPos) === 45) {
              s1 = peg$c71;
              peg$currPos++;
            } else {
              s1 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c72);
              }
            }
            if (s1 === peg$FAILED) {
              if (input.charCodeAt(peg$currPos) === 8722) {
                s1 = peg$c73;
                peg$currPos++;
              } else {
                s1 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c74);
                }
              }
              if (s1 === peg$FAILED) {
                if (input.charCodeAt(peg$currPos) === 43) {
                  s1 = peg$c75;
                  peg$currPos++;
                } else {
                  s1 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c76);
                  }
                }
              }
            }
            if (s1 === peg$FAILED) {
              s1 = null;
            }
            if (s1 !== peg$FAILED) {
              s2 = [];
              s3 = peg$parse\u03B1n();
              if (s3 !== peg$FAILED) {
                while (s3 !== peg$FAILED) {
                  s2.push(s3);
                  s3 = peg$parse\u03B1n();
                }
              } else {
                s2 = peg$FAILED;
              }
              if (s2 === peg$FAILED) {
                s2 = [];
                if (peg$c5.test(input.charAt(peg$currPos))) {
                  s3 = input.charAt(peg$currPos);
                  peg$currPos++;
                } else {
                  s3 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c6);
                  }
                }
                if (s3 !== peg$FAILED) {
                  while (s3 !== peg$FAILED) {
                    s2.push(s3);
                    if (peg$c5.test(input.charAt(peg$currPos))) {
                      s3 = input.charAt(peg$currPos);
                      peg$currPos++;
                    } else {
                      s3 = peg$FAILED;
                      if (peg$silentFails === 0) {
                        peg$fail(peg$c6);
                      }
                    }
                  }
                } else {
                  s2 = peg$FAILED;
                }
                if (s2 === peg$FAILED) {
                  if (input.charCodeAt(peg$currPos) === 8734) {
                    s2 = peg$c77;
                    peg$currPos++;
                  } else {
                    s2 = peg$FAILED;
                    if (peg$silentFails === 0) {
                      peg$fail(peg$c78);
                    }
                  }
                }
              }
              if (s2 !== peg$FAILED) {
                s1 = [s1, s2];
                s0 = s1;
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseunicodeFraction() {
            var s0;
            var key = peg$currPos * 151 + 29, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (peg$c79.test(input.charAt(peg$currPos))) {
              s0 = input.charAt(peg$currPos);
              peg$currPos++;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c80);
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseopEnclosedMatrix() {
            var s0;
            var key = peg$currPos * 151 + 30, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (peg$c81.test(input.charAt(peg$currPos))) {
              s0 = input.charAt(peg$currPos);
              peg$currPos++;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c82);
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseopAbs() {
            var s0;
            var key = peg$currPos * 151 + 31, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (peg$c83.test(input.charAt(peg$currPos))) {
              s0 = input.charAt(peg$currPos);
              peg$currPos++;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c84);
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseopArray() {
            var s0;
            var key = peg$currPos * 151 + 32, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (input.charCodeAt(peg$currPos) === 9608) {
              s0 = peg$c85;
              peg$currPos++;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c86);
              }
            }
            if (s0 === peg$FAILED) {
              if (input.charCodeAt(peg$currPos) === 9632) {
                s0 = peg$c87;
                peg$currPos++;
              } else {
                s0 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c88);
                }
              }
              if (s0 === peg$FAILED) {
                if (input.charCodeAt(peg$currPos) === 64) {
                  s0 = peg$c89;
                  peg$currPos++;
                } else {
                  s0 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c90);
                  }
                }
                if (s0 === peg$FAILED) {
                  if (input.charCodeAt(peg$currPos) === 38) {
                    s0 = peg$c91;
                    peg$currPos++;
                  } else {
                    s0 = peg$FAILED;
                    if (peg$silentFails === 0) {
                      peg$fail(peg$c92);
                    }
                  }
                  if (s0 === peg$FAILED) {
                    if (input.charCodeAt(peg$currPos) === 9400) {
                      s0 = peg$c93;
                      peg$currPos++;
                    } else {
                      s0 = peg$FAILED;
                      if (peg$silentFails === 0) {
                        peg$fail(peg$c94);
                      }
                    }
                  }
                }
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseopOpen() {
            var s0;
            var key = peg$currPos * 151 + 33, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (peg$c95.test(input.charAt(peg$currPos))) {
              s0 = input.charAt(peg$currPos);
              peg$currPos++;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c96);
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseopClose() {
            var s0;
            var key = peg$currPos * 151 + 34, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (peg$c97.test(input.charAt(peg$currPos))) {
              s0 = input.charAt(peg$currPos);
              peg$currPos++;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c98);
              }
            }
            if (s0 === peg$FAILED) {
              if (input.charCodeAt(peg$currPos) === 93) {
                s0 = peg$c99;
                peg$currPos++;
              } else {
                s0 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c100);
                }
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseopDecimal() {
            var s0;
            var key = peg$currPos * 151 + 35, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (input.charCodeAt(peg$currPos) === 46) {
              s0 = peg$c101;
              peg$currPos++;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c102);
              }
            }
            if (s0 === peg$FAILED) {
              if (input.charCodeAt(peg$currPos) === 44) {
                s0 = peg$c103;
                peg$currPos++;
              } else {
                s0 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c104);
                }
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseopHbracket() {
            var s0;
            var key = peg$currPos * 151 + 36, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (peg$c105.test(input.charAt(peg$currPos))) {
              s0 = input.charAt(peg$currPos);
              peg$currPos++;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c106);
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseopStretchyArrow() {
            var s0;
            var key = peg$currPos * 151 + 37, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (peg$c107.test(input.charAt(peg$currPos))) {
              s0 = input.charAt(peg$currPos);
              peg$currPos++;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c108);
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseopNary() {
            var s0;
            var key = peg$currPos * 151 + 38, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (peg$c109.test(input.charAt(peg$currPos))) {
              s0 = input.charAt(peg$currPos);
              peg$currPos++;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c110);
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseopNaryand() {
            var s0;
            var key = peg$currPos * 151 + 39, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (input.charCodeAt(peg$currPos) === 9618) {
              s0 = peg$c111;
              peg$currPos++;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c112);
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseopAtop() {
            var s0;
            var key = peg$currPos * 151 + 40, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (input.charCodeAt(peg$currPos) === 166) {
              s0 = peg$c113;
              peg$currPos++;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c114);
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseopChoose() {
            var s0;
            var key = peg$currPos * 151 + 41, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (input.charCodeAt(peg$currPos) === 9374) {
              s0 = peg$c115;
              peg$currPos++;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c116);
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseopFraction() {
            var s0;
            var key = peg$currPos * 151 + 42, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (input.charCodeAt(peg$currPos) === 47) {
              s0 = peg$c117;
              peg$currPos++;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c118);
              }
            }
            if (s0 === peg$FAILED) {
              if (input.charCodeAt(peg$currPos) === 8260) {
                s0 = peg$c119;
                peg$currPos++;
              } else {
                s0 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c120);
                }
              }
              if (s0 === peg$FAILED) {
                if (input.charCodeAt(peg$currPos) === 8725) {
                  s0 = peg$c121;
                  peg$currPos++;
                } else {
                  s0 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c122);
                  }
                }
                if (s0 === peg$FAILED) {
                  if (input.charCodeAt(peg$currPos) === 8856) {
                    s0 = peg$c123;
                    peg$currPos++;
                  } else {
                    s0 = peg$FAILED;
                    if (peg$silentFails === 0) {
                      peg$fail(peg$c124);
                    }
                  }
                }
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseopEnclosure() {
            var s0;
            var key = peg$currPos * 151 + 43, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (input.charCodeAt(peg$currPos) === 9645) {
              s0 = peg$c125;
              peg$currPos++;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c126);
              }
            }
            if (s0 === peg$FAILED) {
              if (input.charCodeAt(peg$currPos) === 772) {
                s0 = peg$c127;
                peg$currPos++;
              } else {
                s0 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c128);
                }
              }
              if (s0 === peg$FAILED) {
                if (input.charCodeAt(peg$currPos) === 9601) {
                  s0 = peg$c129;
                  peg$currPos++;
                } else {
                  s0 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c130);
                  }
                }
                if (s0 === peg$FAILED) {
                  if (input.charCodeAt(peg$currPos) === 9634) {
                    s0 = peg$c131;
                    peg$currPos++;
                  } else {
                    s0 = peg$FAILED;
                    if (peg$silentFails === 0) {
                      peg$fail(peg$c132);
                    }
                  }
                  if (s0 === peg$FAILED) {
                    if (input.charCodeAt(peg$currPos) === 9711) {
                      s0 = peg$c133;
                      peg$currPos++;
                    } else {
                      s0 = peg$FAILED;
                      if (peg$silentFails === 0) {
                        peg$fail(peg$c134);
                      }
                    }
                    if (s0 === peg$FAILED) {
                      if (input.charCodeAt(peg$currPos) === 10188) {
                        s0 = peg$c135;
                        peg$currPos++;
                      } else {
                        s0 = peg$FAILED;
                        if (peg$silentFails === 0) {
                          peg$fail(peg$c136);
                        }
                      }
                      if (s0 === peg$FAILED) {
                        if (input.charCodeAt(peg$currPos) === 8423) {
                          s0 = peg$c137;
                          peg$currPos++;
                        } else {
                          s0 = peg$FAILED;
                          if (peg$silentFails === 0) {
                            peg$fail(peg$c138);
                          }
                        }
                        if (s0 === peg$FAILED) {
                          if (input.charCodeAt(peg$currPos) === 11053) {
                            s0 = peg$c139;
                            peg$currPos++;
                          } else {
                            s0 = peg$FAILED;
                            if (peg$silentFails === 0) {
                              peg$fail(peg$c140);
                            }
                          }
                          if (s0 === peg$FAILED) {
                            if (input.charCodeAt(peg$currPos) === 9585) {
                              s0 = peg$c141;
                              peg$currPos++;
                            } else {
                              s0 = peg$FAILED;
                              if (peg$silentFails === 0) {
                                peg$fail(peg$c142);
                              }
                            }
                            if (s0 === peg$FAILED) {
                              if (input.charCodeAt(peg$currPos) === 9586) {
                                s0 = peg$c143;
                                peg$currPos++;
                              } else {
                                s0 = peg$FAILED;
                                if (peg$silentFails === 0) {
                                  peg$fail(peg$c144);
                                }
                              }
                              if (s0 === peg$FAILED) {
                                if (input.charCodeAt(peg$currPos) === 9587) {
                                  s0 = peg$c145;
                                  peg$currPos++;
                                } else {
                                  s0 = peg$FAILED;
                                  if (peg$silentFails === 0) {
                                    peg$fail(peg$c146);
                                  }
                                }
                                if (s0 === peg$FAILED) {
                                  if (input.charCodeAt(peg$currPos) === 9427) {
                                    s0 = peg$c147;
                                    peg$currPos++;
                                  } else {
                                    s0 = peg$FAILED;
                                    if (peg$silentFails === 0) {
                                      peg$fail(peg$c148);
                                    }
                                  }
                                }
                              }
                            }
                          }
                        }
                      }
                    }
                  }
                }
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseopEqNumber() {
            var s0;
            var key = peg$currPos * 151 + 44, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (input.charCodeAt(peg$currPos) === 35) {
              s0 = peg$c149;
              peg$currPos++;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c150);
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseopPhantom() {
            var s0;
            var key = peg$currPos * 151 + 45, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (input.charCodeAt(peg$currPos) === 10209) {
              s0 = peg$c151;
              peg$currPos++;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c152);
              }
            }
            if (s0 === peg$FAILED) {
              if (input.charCodeAt(peg$currPos) === 11012) {
                s0 = peg$c153;
                peg$currPos++;
              } else {
                s0 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c154);
                }
              }
              if (s0 === peg$FAILED) {
                if (input.charCodeAt(peg$currPos) === 8691) {
                  s0 = peg$c155;
                  peg$currPos++;
                } else {
                  s0 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c156);
                  }
                }
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseopSmash() {
            var s0;
            var key = peg$currPos * 151 + 46, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (input.charCodeAt(peg$currPos) === 11021) {
              s0 = peg$c157;
              peg$currPos++;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c158);
              }
            }
            if (s0 === peg$FAILED) {
              if (input.charCodeAt(peg$currPos) === 11014) {
                s0 = peg$c159;
                peg$currPos++;
              } else {
                s0 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c160);
                }
              }
              if (s0 === peg$FAILED) {
                if (input.charCodeAt(peg$currPos) === 11015) {
                  s0 = peg$c161;
                  peg$currPos++;
                } else {
                  s0 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c162);
                  }
                }
                if (s0 === peg$FAILED) {
                  if (input.charCodeAt(peg$currPos) === 11020) {
                    s0 = peg$c163;
                    peg$currPos++;
                  } else {
                    s0 = peg$FAILED;
                    if (peg$silentFails === 0) {
                      peg$fail(peg$c164);
                    }
                  }
                }
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseopAbstractBox() {
            var s0;
            var key = peg$currPos * 151 + 47, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (input.charCodeAt(peg$currPos) === 9633) {
              s0 = peg$c165;
              peg$currPos++;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c166);
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseopRoot() {
            var s0;
            var key = peg$currPos * 151 + 48, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (input.charCodeAt(peg$currPos) === 8730) {
              s0 = peg$c167;
              peg$currPos++;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c168);
              }
            }
            if (s0 === peg$FAILED) {
              if (input.charCodeAt(peg$currPos) === 8731) {
                s0 = peg$c169;
                peg$currPos++;
              } else {
                s0 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c170);
                }
              }
              if (s0 === peg$FAILED) {
                if (input.charCodeAt(peg$currPos) === 8732) {
                  s0 = peg$c171;
                  peg$currPos++;
                } else {
                  s0 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c172);
                  }
                }
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseopSelection() {
            var s0;
            var key = peg$currPos * 151 + 49, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (input.charCodeAt(peg$currPos) === 9398) {
              s0 = peg$c173;
              peg$currPos++;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c174);
              }
            }
            if (s0 === peg$FAILED) {
              if (input.charCodeAt(peg$currPos) === 9403) {
                s0 = peg$c175;
                peg$currPos++;
              } else {
                s0 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c176);
                }
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseopScript() {
            var s0;
            var key = peg$currPos * 151 + 50, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (peg$c177.test(input.charAt(peg$currPos))) {
              s0 = input.charAt(peg$currPos);
              peg$currPos++;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c178);
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseopSubSup() {
            var s0;
            var key = peg$currPos * 151 + 51, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (input.charCodeAt(peg$currPos) === 95) {
              s0 = peg$c179;
              peg$currPos++;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c180);
              }
            }
            if (s0 === peg$FAILED) {
              if (input.charCodeAt(peg$currPos) === 94) {
                s0 = peg$c181;
                peg$currPos++;
              } else {
                s0 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c182);
                }
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseopSubSupEtc() {
            var s0;
            var key = peg$currPos * 151 + 52, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (peg$c183.test(input.charAt(peg$currPos))) {
              s0 = input.charAt(peg$currPos);
              peg$currPos++;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c184);
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseopAboveBelow() {
            var s0;
            var key = peg$currPos * 151 + 53, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (input.charCodeAt(peg$currPos) === 9516) {
              s0 = peg$c185;
              peg$currPos++;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c186);
              }
            }
            if (s0 === peg$FAILED) {
              if (input.charCodeAt(peg$currPos) === 9524) {
                s0 = peg$c187;
                peg$currPos++;
              } else {
                s0 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c188);
                }
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseopSizeOverride() {
            var s0;
            var key = peg$currPos * 151 + 54, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (input.charCodeAt(peg$currPos) === 8498) {
              s0 = peg$c189;
              peg$currPos++;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c190);
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseopColor() {
            var s0;
            var key = peg$currPos * 151 + 55, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (input.charCodeAt(peg$currPos) === 9998) {
              s0 = peg$c191;
              peg$currPos++;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c192);
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseopBgColor() {
            var s0;
            var key = peg$currPos * 151 + 56, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (input.charCodeAt(peg$currPos) === 9729) {
              s0 = peg$c193;
              peg$currPos++;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c194);
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseopCommentOpen() {
            var s0;
            var key = peg$currPos * 151 + 57, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (input.charCodeAt(peg$currPos) === 10999) {
              s0 = peg$c195;
              peg$currPos++;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c196);
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseopCommentClose() {
            var s0;
            var key = peg$currPos * 151 + 58, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (input.charCodeAt(peg$currPos) === 11e3) {
              s0 = peg$c197;
              peg$currPos++;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c198);
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseopTt() {
            var s0;
            var key = peg$currPos * 151 + 59, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (input.charCodeAt(peg$currPos) === 65495) {
              s0 = peg$c199;
              peg$currPos++;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c200);
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseopBuildup() {
            var s0;
            var key = peg$currPos * 151 + 60, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (peg$c201.test(input.charAt(peg$currPos))) {
              s0 = input.charAt(peg$currPos);
              peg$currPos++;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c202);
              }
            }
            if (s0 === peg$FAILED) {
              if (input.charCodeAt(peg$currPos) === 93) {
                s0 = peg$c99;
                peg$currPos++;
              } else {
                s0 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c100);
                }
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseother() {
            var s0, s1, s2;
            var key = peg$currPos * 151 + 61, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$currPos;
            peg$silentFails++;
            s2 = peg$parse_();
            if (s2 === peg$FAILED) {
              s2 = peg$parse\u03B1n();
              if (s2 === peg$FAILED) {
                s2 = peg$parsenn();
                if (s2 === peg$FAILED) {
                  s2 = peg$parsediacritic();
                  if (s2 === peg$FAILED) {
                    s2 = peg$parseunicodeFraction();
                    if (s2 === peg$FAILED) {
                      s2 = peg$parseopBuildup();
                      if (s2 === peg$FAILED) {
                        if (input.charCodeAt(peg$currPos) === 10) {
                          s2 = peg$c0;
                          peg$currPos++;
                        } else {
                          s2 = peg$FAILED;
                          if (peg$silentFails === 0) {
                            peg$fail(peg$c1);
                          }
                        }
                      }
                    }
                  }
                }
              }
            }
            peg$silentFails--;
            if (s2 === peg$FAILED) {
              s1 = void 0;
            } else {
              peg$currPos = s1;
              s1 = peg$FAILED;
            }
            if (s1 !== peg$FAILED) {
              s2 = peg$parsechar();
              if (s2 !== peg$FAILED) {
                s1 = [s1, s2];
                s0 = s1;
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseexp() {
            var s0, s1, s2, s3, s4, s5;
            var key = peg$currPos * 151 + 62, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parse__();
            if (s1 === peg$FAILED) {
              s1 = null;
            }
            if (s1 !== peg$FAILED) {
              s2 = [];
              s3 = peg$currPos;
              s4 = peg$parseelement();
              if (s4 === peg$FAILED) {
                s4 = peg$parseoperator();
              }
              if (s4 !== peg$FAILED) {
                s5 = peg$parse__();
                if (s5 === peg$FAILED) {
                  s5 = null;
                }
                if (s5 !== peg$FAILED) {
                  s4 = [s4, s5];
                  s3 = s4;
                } else {
                  peg$currPos = s3;
                  s3 = peg$FAILED;
                }
              } else {
                peg$currPos = s3;
                s3 = peg$FAILED;
              }
              if (s3 !== peg$FAILED) {
                while (s3 !== peg$FAILED) {
                  s2.push(s3);
                  s3 = peg$currPos;
                  s4 = peg$parseelement();
                  if (s4 === peg$FAILED) {
                    s4 = peg$parseoperator();
                  }
                  if (s4 !== peg$FAILED) {
                    s5 = peg$parse__();
                    if (s5 === peg$FAILED) {
                      s5 = null;
                    }
                    if (s5 !== peg$FAILED) {
                      s4 = [s4, s5];
                      s3 = s4;
                    } else {
                      peg$currPos = s3;
                      s3 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s3;
                    s3 = peg$FAILED;
                  }
                }
              } else {
                s2 = peg$FAILED;
              }
              if (s2 !== peg$FAILED) {
                peg$savedPos = s0;
                s1 = peg$c203(s2);
                s0 = s1;
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseoperator() {
            var s0, s1, s2;
            var key = peg$currPos * 151 + 63, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            if (input.charCodeAt(peg$currPos) === 8199) {
              s1 = peg$c204;
              peg$currPos++;
            } else {
              s1 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c205);
              }
            }
            if (s1 !== peg$FAILED) {
              peg$savedPos = s0;
              s1 = peg$c206();
            }
            s0 = s1;
            if (s0 === peg$FAILED) {
              s0 = peg$currPos;
              s1 = peg$parsemathspaces();
              if (s1 !== peg$FAILED) {
                peg$savedPos = s0;
                s1 = peg$c207(s1);
              }
              s0 = s1;
              if (s0 === peg$FAILED) {
                s0 = peg$currPos;
                if (input.substr(peg$currPos, 3) === peg$c208) {
                  s1 = peg$c208;
                  peg$currPos += 3;
                } else {
                  s1 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c209);
                  }
                }
                if (s1 !== peg$FAILED) {
                  peg$savedPos = s0;
                  s1 = peg$c210();
                }
                s0 = s1;
                if (s0 === peg$FAILED) {
                  s0 = peg$currPos;
                  if (input.substr(peg$currPos, 2) === peg$c211) {
                    s1 = peg$c211;
                    peg$currPos += 2;
                  } else {
                    s1 = peg$FAILED;
                    if (peg$silentFails === 0) {
                      peg$fail(peg$c212);
                    }
                  }
                  if (s1 !== peg$FAILED) {
                    peg$savedPos = s0;
                    s1 = peg$c213();
                  }
                  s0 = s1;
                  if (s0 === peg$FAILED) {
                    s0 = peg$currPos;
                    s1 = peg$currPos;
                    peg$silentFails++;
                    s2 = peg$parsebasicOperator();
                    peg$silentFails--;
                    if (s2 !== peg$FAILED) {
                      peg$currPos = s1;
                      s1 = void 0;
                    } else {
                      s1 = peg$FAILED;
                    }
                    if (s1 !== peg$FAILED) {
                      s2 = peg$parsesubsupScript();
                      if (s2 === peg$FAILED) {
                        s2 = peg$parseabovebelowScript();
                      }
                      if (s2 !== peg$FAILED) {
                        peg$savedPos = s0;
                        s1 = peg$c214(s2);
                        s0 = s1;
                      } else {
                        peg$currPos = s0;
                        s0 = peg$FAILED;
                      }
                    } else {
                      peg$currPos = s0;
                      s0 = peg$FAILED;
                    }
                    if (s0 === peg$FAILED) {
                      s0 = peg$parsebasicOperator();
                    }
                  }
                }
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsebasicOperator() {
            var s0, s1;
            var key = peg$currPos * 151 + 64, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$parsenegatedOperator();
            if (s0 === peg$FAILED) {
              s0 = peg$currPos;
              s1 = peg$parserawOperator();
              if (s1 !== peg$FAILED) {
                peg$savedPos = s0;
                s1 = peg$c215(s1);
              }
              s0 = s1;
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsenegatedOperator() {
            var s0, s1, s2;
            var key = peg$currPos * 151 + 65, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parserawOperator();
            if (s1 !== peg$FAILED) {
              if (input.charCodeAt(peg$currPos) === 824) {
                s2 = peg$c216;
                peg$currPos++;
              } else {
                s2 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c217);
                }
              }
              if (s2 !== peg$FAILED) {
                peg$savedPos = s0;
                s1 = peg$c218(s1);
                s0 = s1;
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            if (s0 === peg$FAILED) {
              s0 = peg$currPos;
              if (input.charCodeAt(peg$currPos) === 47) {
                s1 = peg$c117;
                peg$currPos++;
              } else {
                s1 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c118);
                }
              }
              if (s1 !== peg$FAILED) {
                s2 = peg$parserawOperator();
                if (s2 !== peg$FAILED) {
                  peg$savedPos = s0;
                  s1 = peg$c218(s2);
                  s0 = s1;
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parserawOperator() {
            var s0, s1, s2;
            var key = peg$currPos * 151 + 66, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$parsemappedOperator();
            if (s0 === peg$FAILED) {
              s0 = peg$currPos;
              s1 = peg$currPos;
              peg$silentFails++;
              if (input.charCodeAt(peg$currPos) === 34) {
                s2 = peg$c219;
                peg$currPos++;
              } else {
                s2 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c220);
                }
              }
              peg$silentFails--;
              if (s2 === peg$FAILED) {
                s1 = void 0;
              } else {
                peg$currPos = s1;
                s1 = peg$FAILED;
              }
              if (s1 !== peg$FAILED) {
                s2 = peg$parseother();
                if (s2 !== peg$FAILED) {
                  peg$savedPos = s0;
                  s1 = peg$c221(s2);
                  s0 = s1;
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsemappedOperator() {
            var s0, s1;
            var key = peg$currPos * 151 + 67, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            if (input.charCodeAt(peg$currPos) === 42) {
              s1 = peg$c222;
              peg$currPos++;
            } else {
              s1 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c223);
              }
            }
            if (s1 !== peg$FAILED) {
              peg$savedPos = s0;
              s1 = peg$c224();
            }
            s0 = s1;
            if (s0 === peg$FAILED) {
              s0 = peg$currPos;
              if (input.substr(peg$currPos, 2) === peg$c225) {
                s1 = peg$c225;
                peg$currPos += 2;
              } else {
                s1 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c226);
                }
              }
              if (s1 !== peg$FAILED) {
                peg$savedPos = s0;
                s1 = peg$c227();
              }
              s0 = s1;
              if (s0 === peg$FAILED) {
                s0 = peg$currPos;
                if (input.charCodeAt(peg$currPos) === 45) {
                  s1 = peg$c71;
                  peg$currPos++;
                } else {
                  s1 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c72);
                  }
                }
                if (s1 !== peg$FAILED) {
                  peg$savedPos = s0;
                  s1 = peg$c228();
                }
                s0 = s1;
                if (s0 === peg$FAILED) {
                  s0 = peg$currPos;
                  if (input.substr(peg$currPos, 2) === peg$c229) {
                    s1 = peg$c229;
                    peg$currPos += 2;
                  } else {
                    s1 = peg$FAILED;
                    if (peg$silentFails === 0) {
                      peg$fail(peg$c230);
                    }
                  }
                  if (s1 !== peg$FAILED) {
                    peg$savedPos = s0;
                    s1 = peg$c231();
                  }
                  s0 = s1;
                  if (s0 === peg$FAILED) {
                    s0 = peg$currPos;
                    if (input.substr(peg$currPos, 2) === peg$c232) {
                      s1 = peg$c232;
                      peg$currPos += 2;
                    } else {
                      s1 = peg$FAILED;
                      if (peg$silentFails === 0) {
                        peg$fail(peg$c233);
                      }
                    }
                    if (s1 !== peg$FAILED) {
                      peg$savedPos = s0;
                      s1 = peg$c234();
                    }
                    s0 = s1;
                    if (s0 === peg$FAILED) {
                      s0 = peg$currPos;
                      if (input.substr(peg$currPos, 2) === peg$c235) {
                        s1 = peg$c235;
                        peg$currPos += 2;
                      } else {
                        s1 = peg$FAILED;
                        if (peg$silentFails === 0) {
                          peg$fail(peg$c236);
                        }
                      }
                      if (s1 !== peg$FAILED) {
                        peg$savedPos = s0;
                        s1 = peg$c237();
                      }
                      s0 = s1;
                      if (s0 === peg$FAILED) {
                        s0 = peg$currPos;
                        if (input.substr(peg$currPos, 2) === peg$c238) {
                          s1 = peg$c238;
                          peg$currPos += 2;
                        } else {
                          s1 = peg$FAILED;
                          if (peg$silentFails === 0) {
                            peg$fail(peg$c239);
                          }
                        }
                        if (s1 !== peg$FAILED) {
                          peg$savedPos = s0;
                          s1 = peg$c240();
                        }
                        s0 = s1;
                        if (s0 === peg$FAILED) {
                          s0 = peg$currPos;
                          if (input.substr(peg$currPos, 2) === peg$c241) {
                            s1 = peg$c241;
                            peg$currPos += 2;
                          } else {
                            s1 = peg$FAILED;
                            if (peg$silentFails === 0) {
                              peg$fail(peg$c242);
                            }
                          }
                          if (s1 !== peg$FAILED) {
                            peg$savedPos = s0;
                            s1 = peg$c243();
                          }
                          s0 = s1;
                          if (s0 === peg$FAILED) {
                            s0 = peg$currPos;
                            if (input.substr(peg$currPos, 2) === peg$c244) {
                              s1 = peg$c244;
                              peg$currPos += 2;
                            } else {
                              s1 = peg$FAILED;
                              if (peg$silentFails === 0) {
                                peg$fail(peg$c245);
                              }
                            }
                            if (s1 !== peg$FAILED) {
                              peg$savedPos = s0;
                              s1 = peg$c246();
                            }
                            s0 = s1;
                            if (s0 === peg$FAILED) {
                              s0 = peg$currPos;
                              if (input.substr(peg$currPos, 2) === peg$c247) {
                                s1 = peg$c247;
                                peg$currPos += 2;
                              } else {
                                s1 = peg$FAILED;
                                if (peg$silentFails === 0) {
                                  peg$fail(peg$c248);
                                }
                              }
                              if (s1 !== peg$FAILED) {
                                peg$savedPos = s0;
                                s1 = peg$c249();
                              }
                              s0 = s1;
                              if (s0 === peg$FAILED) {
                                s0 = peg$currPos;
                                if (input.substr(peg$currPos, 2) === peg$c250) {
                                  s1 = peg$c250;
                                  peg$currPos += 2;
                                } else {
                                  s1 = peg$FAILED;
                                  if (peg$silentFails === 0) {
                                    peg$fail(peg$c251);
                                  }
                                }
                                if (s1 !== peg$FAILED) {
                                  peg$savedPos = s0;
                                  s1 = peg$c252();
                                }
                                s0 = s1;
                                if (s0 === peg$FAILED) {
                                  s0 = peg$currPos;
                                  if (input.substr(peg$currPos, 2) === peg$c253) {
                                    s1 = peg$c253;
                                    peg$currPos += 2;
                                  } else {
                                    s1 = peg$FAILED;
                                    if (peg$silentFails === 0) {
                                      peg$fail(peg$c254);
                                    }
                                  }
                                  if (s1 !== peg$FAILED) {
                                    peg$savedPos = s0;
                                    s1 = peg$c255();
                                  }
                                  s0 = s1;
                                  if (s0 === peg$FAILED) {
                                    s0 = peg$currPos;
                                    if (input.substr(peg$currPos, 2) === peg$c256) {
                                      s1 = peg$c256;
                                      peg$currPos += 2;
                                    } else {
                                      s1 = peg$FAILED;
                                      if (peg$silentFails === 0) {
                                        peg$fail(peg$c257);
                                      }
                                    }
                                    if (s1 !== peg$FAILED) {
                                      peg$savedPos = s0;
                                      s1 = peg$c258();
                                    }
                                    s0 = s1;
                                    if (s0 === peg$FAILED) {
                                      s0 = peg$currPos;
                                      if (input.substr(peg$currPos, 2) === peg$c259) {
                                        s1 = peg$c259;
                                        peg$currPos += 2;
                                      } else {
                                        s1 = peg$FAILED;
                                        if (peg$silentFails === 0) {
                                          peg$fail(peg$c260);
                                        }
                                      }
                                      if (s1 !== peg$FAILED) {
                                        peg$savedPos = s0;
                                        s1 = peg$c261();
                                      }
                                      s0 = s1;
                                      if (s0 === peg$FAILED) {
                                        s0 = peg$currPos;
                                        if (input.substr(peg$currPos, 3) === peg$c262) {
                                          s1 = peg$c262;
                                          peg$currPos += 3;
                                        } else {
                                          s1 = peg$FAILED;
                                          if (peg$silentFails === 0) {
                                            peg$fail(peg$c263);
                                          }
                                        }
                                        if (s1 !== peg$FAILED) {
                                          peg$savedPos = s0;
                                          s1 = peg$c264();
                                        }
                                        s0 = s1;
                                        if (s0 === peg$FAILED) {
                                          s0 = peg$currPos;
                                          if (input.substr(peg$currPos, 3) === peg$c265) {
                                            s1 = peg$c265;
                                            peg$currPos += 3;
                                          } else {
                                            s1 = peg$FAILED;
                                            if (peg$silentFails === 0) {
                                              peg$fail(peg$c266);
                                            }
                                          }
                                          if (s1 !== peg$FAILED) {
                                            peg$savedPos = s0;
                                            s1 = peg$c267();
                                          }
                                          s0 = s1;
                                        }
                                      }
                                    }
                                  }
                                }
                              }
                            }
                          }
                        }
                      }
                    }
                  }
                }
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseelement() {
            var s0, s1, s2, s3, s4, s5, s6, s7, s8;
            var key = peg$currPos * 151 + 68, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$parsearray();
            if (s0 === peg$FAILED) {
              s0 = peg$parseidentityMatrix();
              if (s0 === peg$FAILED) {
                s0 = peg$parsematrix();
                if (s0 === peg$FAILED) {
                  s0 = peg$parsenary();
                  if (s0 === peg$FAILED) {
                    s0 = peg$parsenByMmatrix();
                    if (s0 === peg$FAILED) {
                      s0 = peg$currPos;
                      s1 = peg$parseoperand();
                      if (s1 !== peg$FAILED) {
                        s2 = peg$currPos;
                        peg$silentFails++;
                        s3 = peg$currPos;
                        s4 = peg$parse__();
                        if (s4 === peg$FAILED) {
                          s4 = null;
                        }
                        if (s4 !== peg$FAILED) {
                          s5 = peg$currPos;
                          s6 = peg$parseopFraction();
                          if (s6 !== peg$FAILED) {
                            s7 = peg$currPos;
                            peg$silentFails++;
                            s8 = peg$parserawOperator();
                            peg$silentFails--;
                            if (s8 === peg$FAILED) {
                              s7 = void 0;
                            } else {
                              peg$currPos = s7;
                              s7 = peg$FAILED;
                            }
                            if (s7 !== peg$FAILED) {
                              s6 = [s6, s7];
                              s5 = s6;
                            } else {
                              peg$currPos = s5;
                              s5 = peg$FAILED;
                            }
                          } else {
                            peg$currPos = s5;
                            s5 = peg$FAILED;
                          }
                          if (s5 === peg$FAILED) {
                            s5 = peg$parseopAtop();
                            if (s5 === peg$FAILED) {
                              s5 = peg$parseopChoose();
                            }
                          }
                          if (s5 !== peg$FAILED) {
                            s4 = [s4, s5];
                            s3 = s4;
                          } else {
                            peg$currPos = s3;
                            s3 = peg$FAILED;
                          }
                        } else {
                          peg$currPos = s3;
                          s3 = peg$FAILED;
                        }
                        peg$silentFails--;
                        if (s3 === peg$FAILED) {
                          s2 = void 0;
                        } else {
                          peg$currPos = s2;
                          s2 = peg$FAILED;
                        }
                        if (s2 !== peg$FAILED) {
                          peg$savedPos = s0;
                          s1 = peg$c268(s1);
                          s0 = s1;
                        } else {
                          peg$currPos = s0;
                          s0 = peg$FAILED;
                        }
                      } else {
                        peg$currPos = s0;
                        s0 = peg$FAILED;
                      }
                      if (s0 === peg$FAILED) {
                        s0 = peg$parsefraction();
                        if (s0 === peg$FAILED) {
                          s0 = peg$parseatop();
                          if (s0 === peg$FAILED) {
                            s0 = peg$currPos;
                            s1 = peg$parseopNary();
                            if (s1 !== peg$FAILED) {
                              peg$savedPos = s0;
                              s1 = peg$c269(s1);
                            }
                            s0 = s1;
                          }
                        }
                      }
                    }
                  }
                }
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsearray() {
            var s0, s1, s2, s3;
            var key = peg$currPos * 151 + 69, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            if (input.substr(peg$currPos, 2) === peg$c270) {
              s1 = peg$c270;
              peg$currPos += 2;
            } else {
              s1 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c271);
              }
            }
            if (s1 !== peg$FAILED) {
              s2 = peg$parsearows();
              if (s2 !== peg$FAILED) {
                if (input.charCodeAt(peg$currPos) === 41) {
                  s3 = peg$c272;
                  peg$currPos++;
                } else {
                  s3 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c273);
                  }
                }
                if (s3 !== peg$FAILED) {
                  peg$savedPos = s0;
                  s1 = peg$c274(s2);
                  s0 = s1;
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsearows() {
            var s0, s1, s2, s3, s4, s5;
            var key = peg$currPos * 151 + 70, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parsearow();
            if (s1 !== peg$FAILED) {
              s2 = [];
              s3 = peg$currPos;
              if (input.charCodeAt(peg$currPos) === 64) {
                s4 = peg$c89;
                peg$currPos++;
              } else {
                s4 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c90);
                }
              }
              if (s4 !== peg$FAILED) {
                s5 = peg$parsearow();
                if (s5 !== peg$FAILED) {
                  s4 = [s4, s5];
                  s3 = s4;
                } else {
                  peg$currPos = s3;
                  s3 = peg$FAILED;
                }
              } else {
                peg$currPos = s3;
                s3 = peg$FAILED;
              }
              while (s3 !== peg$FAILED) {
                s2.push(s3);
                s3 = peg$currPos;
                if (input.charCodeAt(peg$currPos) === 64) {
                  s4 = peg$c89;
                  peg$currPos++;
                } else {
                  s4 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c90);
                  }
                }
                if (s4 !== peg$FAILED) {
                  s5 = peg$parsearow();
                  if (s5 !== peg$FAILED) {
                    s4 = [s4, s5];
                    s3 = s4;
                  } else {
                    peg$currPos = s3;
                    s3 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s3;
                  s3 = peg$FAILED;
                }
              }
              if (s2 !== peg$FAILED) {
                peg$savedPos = s0;
                s1 = peg$c275(s1, s2);
                s0 = s1;
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsearow() {
            var s0, s1, s2, s3, s4, s5, s6, s7, s8;
            var key = peg$currPos * 151 + 71, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parse__();
            if (s1 === peg$FAILED) {
              s1 = null;
            }
            if (s1 !== peg$FAILED) {
              s2 = peg$parseexp();
              if (s2 === peg$FAILED) {
                s2 = peg$parseemptycell();
              }
              if (s2 === peg$FAILED) {
                s2 = null;
              }
              if (s2 !== peg$FAILED) {
                s3 = [];
                s4 = peg$currPos;
                s5 = peg$parse__();
                if (s5 === peg$FAILED) {
                  s5 = null;
                }
                if (s5 !== peg$FAILED) {
                  if (input.charCodeAt(peg$currPos) === 38) {
                    s6 = peg$c91;
                    peg$currPos++;
                  } else {
                    s6 = peg$FAILED;
                    if (peg$silentFails === 0) {
                      peg$fail(peg$c92);
                    }
                  }
                  if (s6 !== peg$FAILED) {
                    s7 = peg$parse__();
                    if (s7 === peg$FAILED) {
                      s7 = null;
                    }
                    if (s7 !== peg$FAILED) {
                      s8 = peg$parseexp();
                      if (s8 === peg$FAILED) {
                        s8 = peg$parseemptycell();
                      }
                      if (s8 !== peg$FAILED) {
                        s5 = [s5, s6, s7, s8];
                        s4 = s5;
                      } else {
                        peg$currPos = s4;
                        s4 = peg$FAILED;
                      }
                    } else {
                      peg$currPos = s4;
                      s4 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s4;
                    s4 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s4;
                  s4 = peg$FAILED;
                }
                while (s4 !== peg$FAILED) {
                  s3.push(s4);
                  s4 = peg$currPos;
                  s5 = peg$parse__();
                  if (s5 === peg$FAILED) {
                    s5 = null;
                  }
                  if (s5 !== peg$FAILED) {
                    if (input.charCodeAt(peg$currPos) === 38) {
                      s6 = peg$c91;
                      peg$currPos++;
                    } else {
                      s6 = peg$FAILED;
                      if (peg$silentFails === 0) {
                        peg$fail(peg$c92);
                      }
                    }
                    if (s6 !== peg$FAILED) {
                      s7 = peg$parse__();
                      if (s7 === peg$FAILED) {
                        s7 = null;
                      }
                      if (s7 !== peg$FAILED) {
                        s8 = peg$parseexp();
                        if (s8 === peg$FAILED) {
                          s8 = peg$parseemptycell();
                        }
                        if (s8 !== peg$FAILED) {
                          s5 = [s5, s6, s7, s8];
                          s4 = s5;
                        } else {
                          peg$currPos = s4;
                          s4 = peg$FAILED;
                        }
                      } else {
                        peg$currPos = s4;
                        s4 = peg$FAILED;
                      }
                    } else {
                      peg$currPos = s4;
                      s4 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s4;
                    s4 = peg$FAILED;
                  }
                }
                if (s3 !== peg$FAILED) {
                  s4 = peg$parse__();
                  if (s4 === peg$FAILED) {
                    s4 = null;
                  }
                  if (s4 !== peg$FAILED) {
                    peg$savedPos = s0;
                    s1 = peg$c276(s2, s3);
                    s0 = s1;
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseemptycell() {
            var s0, s1;
            var key = peg$currPos * 151 + 72, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$c53;
            if (s1 !== peg$FAILED) {
              peg$savedPos = s0;
              s1 = peg$c277();
            }
            s0 = s1;
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsematrix() {
            var s0, s1, s2, s3, s4;
            var key = peg$currPos * 151 + 73, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            if (input.substr(peg$currPos, 2) === peg$c278) {
              s1 = peg$c278;
              peg$currPos += 2;
            } else {
              s1 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c279);
              }
            }
            if (s1 !== peg$FAILED) {
              s2 = peg$parsemrows();
              if (s2 !== peg$FAILED) {
                if (input.charCodeAt(peg$currPos) === 41) {
                  s3 = peg$c272;
                  peg$currPos++;
                } else {
                  s3 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c273);
                  }
                }
                if (s3 !== peg$FAILED) {
                  peg$savedPos = s0;
                  s1 = peg$c280(s2);
                  s0 = s1;
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            if (s0 === peg$FAILED) {
              s0 = peg$currPos;
              s1 = peg$parseopEnclosedMatrix();
              if (s1 !== peg$FAILED) {
                if (input.charCodeAt(peg$currPos) === 40) {
                  s2 = peg$c281;
                  peg$currPos++;
                } else {
                  s2 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c282);
                  }
                }
                if (s2 !== peg$FAILED) {
                  s3 = peg$parsemrows();
                  if (s3 !== peg$FAILED) {
                    if (input.charCodeAt(peg$currPos) === 41) {
                      s4 = peg$c272;
                      peg$currPos++;
                    } else {
                      s4 = peg$FAILED;
                      if (peg$silentFails === 0) {
                        peg$fail(peg$c273);
                      }
                    }
                    if (s4 !== peg$FAILED) {
                      peg$savedPos = s0;
                      s1 = peg$c283(s1, s3);
                      s0 = s1;
                    } else {
                      peg$currPos = s0;
                      s0 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsemrows() {
            var s0, s1, s2, s3, s4, s5;
            var key = peg$currPos * 151 + 74, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parsemrow();
            if (s1 !== peg$FAILED) {
              s2 = [];
              s3 = peg$currPos;
              if (input.charCodeAt(peg$currPos) === 64) {
                s4 = peg$c89;
                peg$currPos++;
              } else {
                s4 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c90);
                }
              }
              if (s4 !== peg$FAILED) {
                s5 = peg$parsemrow();
                if (s5 !== peg$FAILED) {
                  s4 = [s4, s5];
                  s3 = s4;
                } else {
                  peg$currPos = s3;
                  s3 = peg$FAILED;
                }
              } else {
                peg$currPos = s3;
                s3 = peg$FAILED;
              }
              while (s3 !== peg$FAILED) {
                s2.push(s3);
                s3 = peg$currPos;
                if (input.charCodeAt(peg$currPos) === 64) {
                  s4 = peg$c89;
                  peg$currPos++;
                } else {
                  s4 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c90);
                  }
                }
                if (s4 !== peg$FAILED) {
                  s5 = peg$parsemrow();
                  if (s5 !== peg$FAILED) {
                    s4 = [s4, s5];
                    s3 = s4;
                  } else {
                    peg$currPos = s3;
                    s3 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s3;
                  s3 = peg$FAILED;
                }
              }
              if (s2 !== peg$FAILED) {
                peg$savedPos = s0;
                s1 = peg$c284(s1, s2);
                s0 = s1;
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsemrow() {
            var s0, s1, s2, s3, s4, s5, s6, s7, s8;
            var key = peg$currPos * 151 + 75, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parse__();
            if (s1 === peg$FAILED) {
              s1 = null;
            }
            if (s1 !== peg$FAILED) {
              s2 = peg$parseexp();
              if (s2 === peg$FAILED) {
                s2 = peg$parseemptycell();
              }
              if (s2 !== peg$FAILED) {
                s3 = [];
                s4 = peg$currPos;
                s5 = peg$parse__();
                if (s5 === peg$FAILED) {
                  s5 = null;
                }
                if (s5 !== peg$FAILED) {
                  if (input.charCodeAt(peg$currPos) === 38) {
                    s6 = peg$c91;
                    peg$currPos++;
                  } else {
                    s6 = peg$FAILED;
                    if (peg$silentFails === 0) {
                      peg$fail(peg$c92);
                    }
                  }
                  if (s6 !== peg$FAILED) {
                    s7 = peg$parse__();
                    if (s7 === peg$FAILED) {
                      s7 = null;
                    }
                    if (s7 !== peg$FAILED) {
                      s8 = peg$parseexp();
                      if (s8 === peg$FAILED) {
                        s8 = peg$parseemptycell();
                      }
                      if (s8 !== peg$FAILED) {
                        s5 = [s5, s6, s7, s8];
                        s4 = s5;
                      } else {
                        peg$currPos = s4;
                        s4 = peg$FAILED;
                      }
                    } else {
                      peg$currPos = s4;
                      s4 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s4;
                    s4 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s4;
                  s4 = peg$FAILED;
                }
                while (s4 !== peg$FAILED) {
                  s3.push(s4);
                  s4 = peg$currPos;
                  s5 = peg$parse__();
                  if (s5 === peg$FAILED) {
                    s5 = null;
                  }
                  if (s5 !== peg$FAILED) {
                    if (input.charCodeAt(peg$currPos) === 38) {
                      s6 = peg$c91;
                      peg$currPos++;
                    } else {
                      s6 = peg$FAILED;
                      if (peg$silentFails === 0) {
                        peg$fail(peg$c92);
                      }
                    }
                    if (s6 !== peg$FAILED) {
                      s7 = peg$parse__();
                      if (s7 === peg$FAILED) {
                        s7 = null;
                      }
                      if (s7 !== peg$FAILED) {
                        s8 = peg$parseexp();
                        if (s8 === peg$FAILED) {
                          s8 = peg$parseemptycell();
                        }
                        if (s8 !== peg$FAILED) {
                          s5 = [s5, s6, s7, s8];
                          s4 = s5;
                        } else {
                          peg$currPos = s4;
                          s4 = peg$FAILED;
                        }
                      } else {
                        peg$currPos = s4;
                        s4 = peg$FAILED;
                      }
                    } else {
                      peg$currPos = s4;
                      s4 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s4;
                    s4 = peg$FAILED;
                  }
                }
                if (s3 !== peg$FAILED) {
                  s4 = peg$parse__();
                  if (s4 === peg$FAILED) {
                    s4 = null;
                  }
                  if (s4 !== peg$FAILED) {
                    peg$savedPos = s0;
                    s1 = peg$c285(s2, s3);
                    s0 = s1;
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsenByMmatrix() {
            var s0, s1, s2, s3, s4;
            var key = peg$currPos * 151 + 76, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parsenASCII();
            if (s1 !== peg$FAILED) {
              if (input.charCodeAt(peg$currPos) === 215) {
                s2 = peg$c286;
                peg$currPos++;
              } else {
                s2 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c287);
                }
              }
              if (s2 !== peg$FAILED) {
                s3 = peg$parsenASCII();
                if (s3 !== peg$FAILED) {
                  if (input.charCodeAt(peg$currPos) === 9632) {
                    s4 = peg$c87;
                    peg$currPos++;
                  } else {
                    s4 = peg$FAILED;
                    if (peg$silentFails === 0) {
                      peg$fail(peg$c88);
                    }
                  }
                  if (s4 === peg$FAILED) {
                    s4 = peg$parseopEnclosedMatrix();
                  }
                  if (s4 !== peg$FAILED) {
                    peg$savedPos = s0;
                    s1 = peg$c288(s1, s3, s4);
                    s0 = s1;
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseidentityMatrix() {
            var s0, s1, s2;
            var key = peg$currPos * 151 + 77, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            if (input.charCodeAt(peg$currPos) === 9632) {
              s1 = peg$c87;
              peg$currPos++;
            } else {
              s1 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c88);
              }
            }
            if (s1 === peg$FAILED) {
              s1 = peg$parseopEnclosedMatrix();
            }
            if (s1 !== peg$FAILED) {
              s2 = peg$parsenASCII();
              if (s2 !== peg$FAILED) {
                peg$savedPos = s0;
                s1 = peg$c289(s1, s2);
                s0 = s1;
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsenary() {
            var s0, s1, s2, s3, s4, s5;
            var key = peg$currPos * 151 + 78, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parseopNary();
            if (s1 !== peg$FAILED) {
              s2 = peg$parsebitmask();
              if (s2 === peg$FAILED) {
                s2 = null;
              }
              if (s2 !== peg$FAILED) {
                s3 = peg$parsescript();
                if (s3 === peg$FAILED) {
                  s3 = peg$parseabscript();
                }
                if (s3 === peg$FAILED) {
                  s3 = null;
                }
                if (s3 !== peg$FAILED) {
                  s4 = peg$parseopNaryand();
                  if (s4 === peg$FAILED) {
                    if (input.charCodeAt(peg$currPos) === 32) {
                      s4 = peg$c8;
                      peg$currPos++;
                    } else {
                      s4 = peg$FAILED;
                      if (peg$silentFails === 0) {
                        peg$fail(peg$c9);
                      }
                    }
                  }
                  if (s4 !== peg$FAILED) {
                    s5 = peg$parseelement();
                    if (s5 !== peg$FAILED) {
                      peg$savedPos = s0;
                      s1 = peg$c290(s1, s2, s3, s5);
                      s0 = s1;
                    } else {
                      peg$currPos = s0;
                      s0 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsephantomSmash() {
            var s0;
            var key = peg$currPos * 151 + 79, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$parsephantom();
            if (s0 === peg$FAILED) {
              s0 = peg$parsesmash();
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsephantom() {
            var s0, s1, s2, s3, s4, s5;
            var key = peg$currPos * 151 + 80, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            if (input.substr(peg$currPos, 2) === peg$c291) {
              s1 = peg$c291;
              peg$currPos += 2;
            } else {
              s1 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c292);
              }
            }
            if (s1 !== peg$FAILED) {
              s2 = peg$parsebitmask();
              if (s2 !== peg$FAILED) {
                if (input.charCodeAt(peg$currPos) === 38) {
                  s3 = peg$c91;
                  peg$currPos++;
                } else {
                  s3 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c92);
                  }
                }
                if (s3 !== peg$FAILED) {
                  s4 = peg$parseexp();
                  if (s4 !== peg$FAILED) {
                    if (input.charCodeAt(peg$currPos) === 41) {
                      s5 = peg$c272;
                      peg$currPos++;
                    } else {
                      s5 = peg$FAILED;
                      if (peg$silentFails === 0) {
                        peg$fail(peg$c273);
                      }
                    }
                    if (s5 !== peg$FAILED) {
                      peg$savedPos = s0;
                      s1 = peg$c293(s2, s4);
                      s0 = s1;
                    } else {
                      peg$currPos = s0;
                      s0 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            if (s0 === peg$FAILED) {
              s0 = peg$currPos;
              s1 = peg$parseopPhantom();
              if (s1 !== peg$FAILED) {
                if (input.charCodeAt(peg$currPos) === 40) {
                  s2 = peg$c281;
                  peg$currPos++;
                } else {
                  s2 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c282);
                  }
                }
                if (s2 !== peg$FAILED) {
                  s3 = peg$parseexp();
                  if (s3 !== peg$FAILED) {
                    if (input.charCodeAt(peg$currPos) === 41) {
                      s4 = peg$c272;
                      peg$currPos++;
                    } else {
                      s4 = peg$FAILED;
                      if (peg$silentFails === 0) {
                        peg$fail(peg$c273);
                      }
                    }
                    if (s4 !== peg$FAILED) {
                      peg$savedPos = s0;
                      s1 = peg$c294(s1, s3);
                      s0 = s1;
                    } else {
                      peg$currPos = s0;
                      s0 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
              if (s0 === peg$FAILED) {
                s0 = peg$currPos;
                s1 = peg$parseopPhantom();
                if (s1 !== peg$FAILED) {
                  s2 = peg$parseoperand();
                  if (s2 !== peg$FAILED) {
                    peg$savedPos = s0;
                    s1 = peg$c294(s1, s2);
                    s0 = s1;
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
                if (s0 === peg$FAILED) {
                  s0 = peg$currPos;
                  s1 = peg$parseopPhantom();
                  if (s1 !== peg$FAILED) {
                    peg$savedPos = s0;
                    s1 = peg$c295(s1);
                  }
                  s0 = s1;
                }
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsesmash() {
            var s0, s1, s2, s3, s4;
            var key = peg$currPos * 151 + 81, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parseopSmash();
            if (s1 !== peg$FAILED) {
              if (input.charCodeAt(peg$currPos) === 40) {
                s2 = peg$c281;
                peg$currPos++;
              } else {
                s2 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c282);
                }
              }
              if (s2 !== peg$FAILED) {
                s3 = peg$parseexp();
                if (s3 !== peg$FAILED) {
                  if (input.charCodeAt(peg$currPos) === 41) {
                    s4 = peg$c272;
                    peg$currPos++;
                  } else {
                    s4 = peg$FAILED;
                    if (peg$silentFails === 0) {
                      peg$fail(peg$c273);
                    }
                  }
                  if (s4 !== peg$FAILED) {
                    peg$savedPos = s0;
                    s1 = peg$c296(s1, s3);
                    s0 = s1;
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            if (s0 === peg$FAILED) {
              s0 = peg$currPos;
              s1 = peg$parseopSmash();
              if (s1 !== peg$FAILED) {
                s2 = peg$parseoperand();
                if (s2 !== peg$FAILED) {
                  peg$savedPos = s0;
                  s1 = peg$c296(s1, s2);
                  s0 = s1;
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
              if (s0 === peg$FAILED) {
                s0 = peg$currPos;
                s1 = peg$parseopSmash();
                if (s1 !== peg$FAILED) {
                  peg$savedPos = s0;
                  s1 = peg$c295(s1);
                }
                s0 = s1;
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsefraction() {
            var s0, s1, s2, s3, s4, s5;
            var key = peg$currPos * 151 + 82, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parseunicodeFraction();
            if (s1 !== peg$FAILED) {
              peg$savedPos = s0;
              s1 = peg$c297(s1);
            }
            s0 = s1;
            if (s0 === peg$FAILED) {
              s0 = peg$currPos;
              s1 = [];
              s2 = peg$currPos;
              s3 = peg$parseoperand();
              if (s3 !== peg$FAILED) {
                s4 = peg$parse_();
                if (s4 === peg$FAILED) {
                  s4 = null;
                }
                if (s4 !== peg$FAILED) {
                  s5 = peg$parseopFraction();
                  if (s5 !== peg$FAILED) {
                    s3 = [s3, s4, s5];
                    s2 = s3;
                  } else {
                    peg$currPos = s2;
                    s2 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s2;
                  s2 = peg$FAILED;
                }
              } else {
                peg$currPos = s2;
                s2 = peg$FAILED;
              }
              if (s2 !== peg$FAILED) {
                while (s2 !== peg$FAILED) {
                  s1.push(s2);
                  s2 = peg$currPos;
                  s3 = peg$parseoperand();
                  if (s3 !== peg$FAILED) {
                    s4 = peg$parse_();
                    if (s4 === peg$FAILED) {
                      s4 = null;
                    }
                    if (s4 !== peg$FAILED) {
                      s5 = peg$parseopFraction();
                      if (s5 !== peg$FAILED) {
                        s3 = [s3, s4, s5];
                        s2 = s3;
                      } else {
                        peg$currPos = s2;
                        s2 = peg$FAILED;
                      }
                    } else {
                      peg$currPos = s2;
                      s2 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s2;
                    s2 = peg$FAILED;
                  }
                }
              } else {
                s1 = peg$FAILED;
              }
              if (s1 !== peg$FAILED) {
                s2 = peg$parseoperand();
                if (s2 !== peg$FAILED) {
                  peg$savedPos = s0;
                  s1 = peg$c298(s1, s2);
                  s0 = s1;
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseatop() {
            var s0, s1, s2, s3, s4, s5, s6;
            var key = peg$currPos * 151 + 83, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = [];
            s2 = peg$currPos;
            s3 = peg$parseoperand();
            if (s3 !== peg$FAILED) {
              s4 = peg$parse__();
              if (s4 === peg$FAILED) {
                s4 = null;
              }
              if (s4 !== peg$FAILED) {
                s5 = peg$parseopAtop();
                if (s5 !== peg$FAILED) {
                  s6 = peg$parse__();
                  if (s6 === peg$FAILED) {
                    s6 = null;
                  }
                  if (s6 !== peg$FAILED) {
                    s3 = [s3, s4, s5, s6];
                    s2 = s3;
                  } else {
                    peg$currPos = s2;
                    s2 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s2;
                  s2 = peg$FAILED;
                }
              } else {
                peg$currPos = s2;
                s2 = peg$FAILED;
              }
            } else {
              peg$currPos = s2;
              s2 = peg$FAILED;
            }
            if (s2 !== peg$FAILED) {
              while (s2 !== peg$FAILED) {
                s1.push(s2);
                s2 = peg$currPos;
                s3 = peg$parseoperand();
                if (s3 !== peg$FAILED) {
                  s4 = peg$parse__();
                  if (s4 === peg$FAILED) {
                    s4 = null;
                  }
                  if (s4 !== peg$FAILED) {
                    s5 = peg$parseopAtop();
                    if (s5 !== peg$FAILED) {
                      s6 = peg$parse__();
                      if (s6 === peg$FAILED) {
                        s6 = null;
                      }
                      if (s6 !== peg$FAILED) {
                        s3 = [s3, s4, s5, s6];
                        s2 = s3;
                      } else {
                        peg$currPos = s2;
                        s2 = peg$FAILED;
                      }
                    } else {
                      peg$currPos = s2;
                      s2 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s2;
                    s2 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s2;
                  s2 = peg$FAILED;
                }
              }
            } else {
              s1 = peg$FAILED;
            }
            if (s1 !== peg$FAILED) {
              s2 = peg$parseoperand();
              if (s2 !== peg$FAILED) {
                peg$savedPos = s0;
                s1 = peg$c299(s1, s2);
                s0 = s1;
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            if (s0 === peg$FAILED) {
              s0 = peg$currPos;
              s1 = peg$parseoperand();
              if (s1 !== peg$FAILED) {
                s2 = peg$parse__();
                if (s2 === peg$FAILED) {
                  s2 = null;
                }
                if (s2 !== peg$FAILED) {
                  s3 = peg$parseopChoose();
                  if (s3 !== peg$FAILED) {
                    s4 = peg$parse__();
                    if (s4 === peg$FAILED) {
                      s4 = null;
                    }
                    if (s4 !== peg$FAILED) {
                      s5 = peg$parseoperand();
                      if (s5 !== peg$FAILED) {
                        peg$savedPos = s0;
                        s1 = peg$c300(s1, s5);
                        s0 = s1;
                      } else {
                        peg$currPos = s0;
                        s0 = peg$FAILED;
                      }
                    } else {
                      peg$currPos = s0;
                      s0 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
              if (s0 === peg$FAILED) {
                s0 = peg$currPos;
                s1 = peg$parseoperand();
                if (s1 !== peg$FAILED) {
                  s2 = peg$parseopFraction();
                  if (s2 === peg$FAILED) {
                    s2 = peg$parseopChoose();
                  }
                  if (s2 !== peg$FAILED) {
                    peg$savedPos = s0;
                    s1 = peg$c301(s1, s2);
                    s0 = s1;
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseoperand() {
            var s0, s1;
            var key = peg$currPos * 151 + 84, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = [];
            s1 = peg$parsefactor();
            if (s1 !== peg$FAILED) {
              while (s1 !== peg$FAILED) {
                s0.push(s1);
                s1 = peg$parsefactor();
              }
            } else {
              s0 = peg$FAILED;
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsetrigName() {
            var s0, s1, s2, s3;
            var key = peg$currPos * 151 + 85, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            if (input.charCodeAt(peg$currPos) === 97) {
              s1 = peg$c302;
              peg$currPos++;
            } else {
              s1 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c303);
              }
            }
            if (s1 === peg$FAILED) {
              s1 = null;
            }
            if (s1 !== peg$FAILED) {
              if (input.substr(peg$currPos, 3) === peg$c304) {
                s2 = peg$c304;
                peg$currPos += 3;
              } else {
                s2 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c305);
                }
              }
              if (s2 === peg$FAILED) {
                if (input.substr(peg$currPos, 3) === peg$c306) {
                  s2 = peg$c306;
                  peg$currPos += 3;
                } else {
                  s2 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c307);
                  }
                }
                if (s2 === peg$FAILED) {
                  if (input.substr(peg$currPos, 3) === peg$c308) {
                    s2 = peg$c308;
                    peg$currPos += 3;
                  } else {
                    s2 = peg$FAILED;
                    if (peg$silentFails === 0) {
                      peg$fail(peg$c309);
                    }
                  }
                  if (s2 === peg$FAILED) {
                    if (input.substr(peg$currPos, 3) === peg$c310) {
                      s2 = peg$c310;
                      peg$currPos += 3;
                    } else {
                      s2 = peg$FAILED;
                      if (peg$silentFails === 0) {
                        peg$fail(peg$c311);
                      }
                    }
                    if (s2 === peg$FAILED) {
                      if (input.substr(peg$currPos, 3) === peg$c312) {
                        s2 = peg$c312;
                        peg$currPos += 3;
                      } else {
                        s2 = peg$FAILED;
                        if (peg$silentFails === 0) {
                          peg$fail(peg$c313);
                        }
                      }
                      if (s2 === peg$FAILED) {
                        if (input.substr(peg$currPos, 3) === peg$c314) {
                          s2 = peg$c314;
                          peg$currPos += 3;
                        } else {
                          s2 = peg$FAILED;
                          if (peg$silentFails === 0) {
                            peg$fail(peg$c315);
                          }
                        }
                      }
                    }
                  }
                }
              }
              if (s2 !== peg$FAILED) {
                if (input.charCodeAt(peg$currPos) === 104) {
                  s3 = peg$c316;
                  peg$currPos++;
                } else {
                  s3 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c317);
                  }
                }
                if (s3 === peg$FAILED) {
                  s3 = null;
                }
                if (s3 !== peg$FAILED) {
                  s1 = [s1, s2, s3];
                  s0 = s1;
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parselimName() {
            var s0;
            var key = peg$currPos * 151 + 86, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (input.substr(peg$currPos, 3) === peg$c318) {
              s0 = peg$c318;
              peg$currPos += 3;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c319);
              }
            }
            if (s0 === peg$FAILED) {
              if (input.substr(peg$currPos, 3) === peg$c320) {
                s0 = peg$c320;
                peg$currPos += 3;
              } else {
                s0 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c321);
                }
              }
              if (s0 === peg$FAILED) {
                if (input.substr(peg$currPos, 2) === peg$c322) {
                  s0 = peg$c322;
                  peg$currPos += 2;
                } else {
                  s0 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c323);
                  }
                }
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsefactor() {
            var s0, s1, s2, s3, s4, s5, s6, s7;
            var key = peg$currPos * 151 + 87, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parsetrigName();
            if (s1 === peg$FAILED) {
              s1 = peg$parselimName();
            }
            if (s1 !== peg$FAILED) {
              s2 = peg$currPos;
              peg$silentFails++;
              s3 = peg$parseopScript();
              peg$silentFails--;
              if (s3 !== peg$FAILED) {
                peg$currPos = s2;
                s2 = void 0;
              } else {
                s2 = peg$FAILED;
              }
              if (s2 !== peg$FAILED) {
                s3 = peg$parsescript();
                if (s3 !== peg$FAILED) {
                  s4 = peg$parse__();
                  if (s4 === peg$FAILED) {
                    s4 = null;
                  }
                  if (s4 !== peg$FAILED) {
                    if (input.charCodeAt(peg$currPos) === 8289) {
                      s5 = peg$c324;
                      peg$currPos++;
                    } else {
                      s5 = peg$FAILED;
                      if (peg$silentFails === 0) {
                        peg$fail(peg$c325);
                      }
                    }
                    if (s5 === peg$FAILED) {
                      s5 = null;
                    }
                    if (s5 !== peg$FAILED) {
                      s6 = peg$parseoperand();
                      if (s6 !== peg$FAILED) {
                        s7 = peg$parse_();
                        if (s7 === peg$FAILED) {
                          s7 = null;
                        }
                        if (s7 !== peg$FAILED) {
                          peg$savedPos = s0;
                          s1 = peg$c326(s1, s3, s6);
                          s0 = s1;
                        } else {
                          peg$currPos = s0;
                          s0 = peg$FAILED;
                        }
                      } else {
                        peg$currPos = s0;
                        s0 = peg$FAILED;
                      }
                    } else {
                      peg$currPos = s0;
                      s0 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            if (s0 === peg$FAILED) {
              s0 = peg$currPos;
              s1 = peg$parselimName();
              if (s1 !== peg$FAILED) {
                if (input.charCodeAt(peg$currPos) === 9516) {
                  s2 = peg$c185;
                  peg$currPos++;
                } else {
                  s2 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c186);
                  }
                }
                if (s2 !== peg$FAILED) {
                  s3 = peg$parseoperand();
                  if (s3 !== peg$FAILED) {
                    s4 = peg$parse__();
                    if (s4 === peg$FAILED) {
                      s4 = null;
                    }
                    if (s4 !== peg$FAILED) {
                      s5 = peg$parseoperand();
                      if (s5 !== peg$FAILED) {
                        peg$savedPos = s0;
                        s1 = peg$c327(s1, s3, s5);
                        s0 = s1;
                      } else {
                        peg$currPos = s0;
                        s0 = peg$FAILED;
                      }
                    } else {
                      peg$currPos = s0;
                      s0 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
              if (s0 === peg$FAILED) {
                s0 = peg$parsepreScript();
                if (s0 === peg$FAILED) {
                  s0 = peg$currPos;
                  s1 = peg$currPos;
                  peg$silentFails++;
                  s2 = peg$parsefunctionName();
                  peg$silentFails--;
                  if (s2 === peg$FAILED) {
                    s1 = void 0;
                  } else {
                    peg$currPos = s1;
                    s1 = peg$FAILED;
                  }
                  if (s1 !== peg$FAILED) {
                    s2 = peg$parseentity();
                    if (s2 !== peg$FAILED) {
                      s3 = peg$currPos;
                      peg$silentFails++;
                      s4 = peg$parseopScript();
                      peg$silentFails--;
                      if (s4 === peg$FAILED) {
                        s3 = void 0;
                      } else {
                        peg$currPos = s3;
                        s3 = peg$FAILED;
                      }
                      if (s3 !== peg$FAILED) {
                        peg$savedPos = s0;
                        s1 = peg$c328(s2);
                        s0 = s1;
                      } else {
                        peg$currPos = s0;
                        s0 = peg$FAILED;
                      }
                    } else {
                      peg$currPos = s0;
                      s0 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                  if (s0 === peg$FAILED) {
                    s0 = peg$parsesubsupScript();
                    if (s0 === peg$FAILED) {
                      s0 = peg$parseabovebelowScript();
                      if (s0 === peg$FAILED) {
                        s0 = peg$currPos;
                        s1 = peg$parsescriptbase();
                        if (s1 !== peg$FAILED) {
                          if (peg$c329.test(input.charAt(peg$currPos))) {
                            s2 = input.charAt(peg$currPos);
                            peg$currPos++;
                          } else {
                            s2 = peg$FAILED;
                            if (peg$silentFails === 0) {
                              peg$fail(peg$c330);
                            }
                          }
                          if (s2 !== peg$FAILED) {
                            peg$savedPos = s0;
                            s1 = peg$c331(s1, s2);
                            s0 = s1;
                          } else {
                            peg$currPos = s0;
                            s0 = peg$FAILED;
                          }
                        } else {
                          peg$currPos = s0;
                          s0 = peg$FAILED;
                        }
                        if (s0 === peg$FAILED) {
                          s0 = peg$parsesfactor();
                        }
                      }
                    }
                  }
                }
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsesubsupScript() {
            var s0, s1, s2, s3, s4;
            var key = peg$currPos * 151 + 88, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$parsesubsupSubsup();
            if (s0 === peg$FAILED) {
              s0 = peg$currPos;
              s1 = peg$parsescriptbase();
              if (s1 !== peg$FAILED) {
                if (input.charCodeAt(peg$currPos) === 95) {
                  s2 = peg$c179;
                  peg$currPos++;
                } else {
                  s2 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c180);
                  }
                }
                if (s2 !== peg$FAILED) {
                  s3 = peg$parsescriptbase();
                  if (s3 !== peg$FAILED) {
                    if (input.charCodeAt(peg$currPos) === 94) {
                      s4 = peg$c181;
                      peg$currPos++;
                    } else {
                      s4 = peg$FAILED;
                      if (peg$silentFails === 0) {
                        peg$fail(peg$c182);
                      }
                    }
                    if (s4 !== peg$FAILED) {
                      peg$savedPos = s0;
                      s1 = peg$c332(s1, s3);
                      s0 = s1;
                    } else {
                      peg$currPos = s0;
                      s0 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
              if (s0 === peg$FAILED) {
                s0 = peg$parsesubsupSubscript();
                if (s0 === peg$FAILED) {
                  s0 = peg$parsesubsupSuperscript();
                }
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsescript() {
            var s0, s1;
            var key = peg$currPos * 151 + 89, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parsesubsup();
            if (s1 === peg$FAILED) {
              s1 = peg$parsesub();
              if (s1 === peg$FAILED) {
                s1 = peg$parsesup();
              }
            }
            if (s1 !== peg$FAILED) {
              peg$savedPos = s0;
              s1 = peg$c333(s1);
            }
            s0 = s1;
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsescriptU() {
            var s0, s1;
            var key = peg$currPos * 151 + 90, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parsesubsupU();
            if (s1 === peg$FAILED) {
              s1 = peg$parsesubU();
              if (s1 === peg$FAILED) {
                s1 = peg$parsesupU();
              }
            }
            if (s1 !== peg$FAILED) {
              peg$savedPos = s0;
              s1 = peg$c333(s1);
            }
            s0 = s1;
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsesubsupSubsup() {
            var s0, s1, s2, s3;
            var key = peg$currPos * 151 + 91, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parsescriptbase();
            if (s1 !== peg$FAILED) {
              s2 = peg$parsesubsup();
              if (s2 !== peg$FAILED) {
                s3 = peg$parse_();
                if (s3 === peg$FAILED) {
                  s3 = null;
                }
                if (s3 !== peg$FAILED) {
                  peg$savedPos = s0;
                  s1 = peg$c334(s1, s2);
                  s0 = s1;
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsesubsup() {
            var s0, s1, s2;
            var key = peg$currPos * 151 + 92, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parsesubU();
            if (s1 !== peg$FAILED) {
              s2 = peg$parsesupU();
              if (s2 === peg$FAILED) {
                s2 = peg$parsesupL();
              }
              if (s2 !== peg$FAILED) {
                peg$savedPos = s0;
                s1 = peg$c335(s1, s2);
                s0 = s1;
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            if (s0 === peg$FAILED) {
              s0 = peg$currPos;
              s1 = peg$parsesupU();
              if (s1 !== peg$FAILED) {
                s2 = peg$parsesubU();
                if (s2 === peg$FAILED) {
                  s2 = peg$parsesubL();
                }
                if (s2 !== peg$FAILED) {
                  peg$savedPos = s0;
                  s1 = peg$c336(s1, s2);
                  s0 = s1;
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
              if (s0 === peg$FAILED) {
                s0 = peg$parsesubsupL();
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsesubsupU() {
            var s0, s1, s2;
            var key = peg$currPos * 151 + 93, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parsesubU();
            if (s1 !== peg$FAILED) {
              s2 = peg$parsesupU();
              if (s2 !== peg$FAILED) {
                peg$savedPos = s0;
                s1 = peg$c335(s1, s2);
                s0 = s1;
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            if (s0 === peg$FAILED) {
              s0 = peg$currPos;
              s1 = peg$parsesupU();
              if (s1 !== peg$FAILED) {
                s2 = peg$parsesubU();
                if (s2 !== peg$FAILED) {
                  peg$savedPos = s0;
                  s1 = peg$c336(s1, s2);
                  s0 = s1;
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsesubsupL() {
            var s0, s1, s2;
            var key = peg$currPos * 151 + 94, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parsesubL();
            if (s1 !== peg$FAILED) {
              s2 = peg$parsesupL();
              if (s2 !== peg$FAILED) {
                peg$savedPos = s0;
                s1 = peg$c335(s1, s2);
                s0 = s1;
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            if (s0 === peg$FAILED) {
              s0 = peg$currPos;
              s1 = peg$parsesupL();
              if (s1 !== peg$FAILED) {
                s2 = peg$parsesubL();
                if (s2 !== peg$FAILED) {
                  peg$savedPos = s0;
                  s1 = peg$c336(s1, s2);
                  s0 = s1;
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsesubsupSubscript() {
            var s0, s1, s2, s3;
            var key = peg$currPos * 151 + 95, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parsescriptbase();
            if (s1 !== peg$FAILED) {
              s2 = peg$parsesub();
              if (s2 !== peg$FAILED) {
                s3 = peg$parse_();
                if (s3 === peg$FAILED) {
                  s3 = null;
                }
                if (s3 !== peg$FAILED) {
                  peg$savedPos = s0;
                  s1 = peg$c337(s1, s2);
                  s0 = s1;
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsesub() {
            var s0;
            var key = peg$currPos * 151 + 96, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$parsesubU();
            if (s0 === peg$FAILED) {
              s0 = peg$parsesubL();
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsesubU() {
            var s0, s1;
            var key = peg$currPos * 151 + 97, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parseunicodeSub();
            if (s1 !== peg$FAILED) {
              peg$savedPos = s0;
              s1 = peg$c338(s1);
            }
            s0 = s1;
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsesubL() {
            var s0, s1, s2, s3, s4;
            var key = peg$currPos * 151 + 98, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = [];
            s2 = peg$currPos;
            if (input.charCodeAt(peg$currPos) === 95) {
              s3 = peg$c179;
              peg$currPos++;
            } else {
              s3 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c180);
              }
            }
            if (s3 !== peg$FAILED) {
              s4 = peg$parsesoperand();
              if (s4 !== peg$FAILED) {
                s3 = [s3, s4];
                s2 = s3;
              } else {
                peg$currPos = s2;
                s2 = peg$FAILED;
              }
            } else {
              peg$currPos = s2;
              s2 = peg$FAILED;
            }
            if (s2 !== peg$FAILED) {
              while (s2 !== peg$FAILED) {
                s1.push(s2);
                s2 = peg$currPos;
                if (input.charCodeAt(peg$currPos) === 95) {
                  s3 = peg$c179;
                  peg$currPos++;
                } else {
                  s3 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c180);
                  }
                }
                if (s3 !== peg$FAILED) {
                  s4 = peg$parsesoperand();
                  if (s4 !== peg$FAILED) {
                    s3 = [s3, s4];
                    s2 = s3;
                  } else {
                    peg$currPos = s2;
                    s2 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s2;
                  s2 = peg$FAILED;
                }
              }
            } else {
              s1 = peg$FAILED;
            }
            if (s1 !== peg$FAILED) {
              peg$savedPos = s0;
              s1 = peg$c339(s1);
            }
            s0 = s1;
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsesubsupSuperscript() {
            var s0, s1, s2, s3;
            var key = peg$currPos * 151 + 99, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parsescriptbase();
            if (s1 !== peg$FAILED) {
              s2 = peg$parsesupL();
              if (s2 !== peg$FAILED) {
                s3 = peg$parse_();
                if (s3 === peg$FAILED) {
                  s3 = null;
                }
                if (s3 !== peg$FAILED) {
                  peg$savedPos = s0;
                  s1 = peg$c337(s1, s2);
                  s0 = s1;
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            if (s0 === peg$FAILED) {
              s0 = peg$currPos;
              s1 = peg$parsescriptbase();
              if (s1 !== peg$FAILED) {
                s2 = peg$parsesupU();
                if (s2 !== peg$FAILED) {
                  peg$savedPos = s0;
                  s1 = peg$c337(s1, s2);
                  s0 = s1;
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsesup() {
            var s0;
            var key = peg$currPos * 151 + 100, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$parsesupU();
            if (s0 === peg$FAILED) {
              s0 = peg$parsesupL();
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsesupU() {
            var s0, s1;
            var key = peg$currPos * 151 + 101, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parseunicodeSup();
            if (s1 !== peg$FAILED) {
              peg$savedPos = s0;
              s1 = peg$c340(s1);
            }
            s0 = s1;
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsesupL() {
            var s0, s1, s2, s3, s4;
            var key = peg$currPos * 151 + 102, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = [];
            s2 = peg$currPos;
            if (input.charCodeAt(peg$currPos) === 94) {
              s3 = peg$c181;
              peg$currPos++;
            } else {
              s3 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c182);
              }
            }
            if (s3 !== peg$FAILED) {
              s4 = peg$parsesoperand();
              if (s4 !== peg$FAILED) {
                s3 = [s3, s4];
                s2 = s3;
              } else {
                peg$currPos = s2;
                s2 = peg$FAILED;
              }
            } else {
              peg$currPos = s2;
              s2 = peg$FAILED;
            }
            if (s2 !== peg$FAILED) {
              while (s2 !== peg$FAILED) {
                s1.push(s2);
                s2 = peg$currPos;
                if (input.charCodeAt(peg$currPos) === 94) {
                  s3 = peg$c181;
                  peg$currPos++;
                } else {
                  s3 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c182);
                  }
                }
                if (s3 !== peg$FAILED) {
                  s4 = peg$parsesoperand();
                  if (s4 !== peg$FAILED) {
                    s3 = [s3, s4];
                    s2 = s3;
                  } else {
                    peg$currPos = s2;
                    s2 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s2;
                  s2 = peg$FAILED;
                }
              }
            } else {
              s1 = peg$FAILED;
            }
            if (s1 !== peg$FAILED) {
              peg$savedPos = s0;
              s1 = peg$c341(s1);
            }
            s0 = s1;
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsepreScript() {
            var s0, s1, s2, s3, s4, s5, s6;
            var key = peg$currPos * 151 + 103, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            if (input.charCodeAt(peg$currPos) === 40) {
              s1 = peg$c281;
              peg$currPos++;
            } else {
              s1 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c282);
              }
            }
            if (s1 !== peg$FAILED) {
              s2 = peg$parse__();
              if (s2 === peg$FAILED) {
                s2 = null;
              }
              if (s2 !== peg$FAILED) {
                s3 = peg$parsescript();
                if (s3 !== peg$FAILED) {
                  s4 = peg$parse__();
                  if (s4 === peg$FAILED) {
                    s4 = null;
                  }
                  if (s4 !== peg$FAILED) {
                    if (input.charCodeAt(peg$currPos) === 41) {
                      s5 = peg$c272;
                      peg$currPos++;
                    } else {
                      s5 = peg$FAILED;
                      if (peg$silentFails === 0) {
                        peg$fail(peg$c273);
                      }
                    }
                    if (s5 !== peg$FAILED) {
                      s6 = peg$parseoperand();
                      if (s6 !== peg$FAILED) {
                        peg$savedPos = s0;
                        s1 = peg$c342(s3, s6);
                        s0 = s1;
                      } else {
                        peg$currPos = s0;
                        s0 = peg$FAILED;
                      }
                    } else {
                      peg$currPos = s0;
                      s0 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            if (s0 === peg$FAILED) {
              s0 = peg$currPos;
              s1 = peg$parsescriptU();
              if (s1 !== peg$FAILED) {
                s2 = peg$parseoperand();
                if (s2 !== peg$FAILED) {
                  peg$savedPos = s0;
                  s1 = peg$c343(s1, s2);
                  s0 = s1;
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
              if (s0 === peg$FAILED) {
                s0 = peg$currPos;
                s1 = peg$parsescript();
                if (s1 !== peg$FAILED) {
                  s2 = peg$parse_();
                  if (s2 !== peg$FAILED) {
                    s3 = peg$parseoperand();
                    if (s3 !== peg$FAILED) {
                      peg$savedPos = s0;
                      s1 = peg$c344(s1, s3);
                      s0 = s1;
                    } else {
                      peg$currPos = s0;
                      s0 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseabovebelowScript() {
            var s0;
            var key = peg$currPos * 151 + 104, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$parseabovebelowAbovebelow();
            if (s0 === peg$FAILED) {
              s0 = peg$parseabovebelowAbove();
              if (s0 === peg$FAILED) {
                s0 = peg$parseabovebelowBelow();
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseabscript() {
            var s0, s1;
            var key = peg$currPos * 151 + 105, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parseabovebelow();
            if (s1 === peg$FAILED) {
              s1 = peg$parseabove();
              if (s1 === peg$FAILED) {
                s1 = peg$parsebelow();
              }
            }
            if (s1 !== peg$FAILED) {
              peg$savedPos = s0;
              s1 = peg$c345(s1);
            }
            s0 = s1;
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseabovebelowAbovebelow() {
            var s0, s1, s2, s3;
            var key = peg$currPos * 151 + 106, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parsescriptbase();
            if (s1 !== peg$FAILED) {
              s2 = peg$parseabovebelow();
              if (s2 !== peg$FAILED) {
                s3 = peg$parse__();
                if (s3 === peg$FAILED) {
                  s3 = null;
                }
                if (s3 !== peg$FAILED) {
                  peg$savedPos = s0;
                  s1 = peg$c346(s1, s2);
                  s0 = s1;
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseabovebelow() {
            var s0, s1, s2, s3, s4;
            var key = peg$currPos * 151 + 107, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            if (input.charCodeAt(peg$currPos) === 9516) {
              s1 = peg$c185;
              peg$currPos++;
            } else {
              s1 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c186);
              }
            }
            if (s1 !== peg$FAILED) {
              s2 = peg$parsesoperand();
              if (s2 !== peg$FAILED) {
                if (input.charCodeAt(peg$currPos) === 9524) {
                  s3 = peg$c187;
                  peg$currPos++;
                } else {
                  s3 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c188);
                  }
                }
                if (s3 !== peg$FAILED) {
                  s4 = peg$parsesoperand();
                  if (s4 !== peg$FAILED) {
                    peg$savedPos = s0;
                    s1 = peg$c347(s2, s4);
                    s0 = s1;
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            if (s0 === peg$FAILED) {
              s0 = peg$currPos;
              if (input.charCodeAt(peg$currPos) === 9524) {
                s1 = peg$c187;
                peg$currPos++;
              } else {
                s1 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c188);
                }
              }
              if (s1 !== peg$FAILED) {
                s2 = peg$parsesoperand();
                if (s2 !== peg$FAILED) {
                  if (input.charCodeAt(peg$currPos) === 9516) {
                    s3 = peg$c185;
                    peg$currPos++;
                  } else {
                    s3 = peg$FAILED;
                    if (peg$silentFails === 0) {
                      peg$fail(peg$c186);
                    }
                  }
                  if (s3 !== peg$FAILED) {
                    s4 = peg$parsesoperand();
                    if (s4 !== peg$FAILED) {
                      peg$savedPos = s0;
                      s1 = peg$c348(s2, s4);
                      s0 = s1;
                    } else {
                      peg$currPos = s0;
                      s0 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseabovebelowAbove() {
            var s0, s1, s2, s3;
            var key = peg$currPos * 151 + 108, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parsescriptbase();
            if (s1 !== peg$FAILED) {
              s2 = peg$parseabove();
              if (s2 !== peg$FAILED) {
                s3 = peg$parse_();
                if (s3 === peg$FAILED) {
                  s3 = null;
                }
                if (s3 !== peg$FAILED) {
                  peg$savedPos = s0;
                  s1 = peg$c346(s1, s2);
                  s0 = s1;
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseabove() {
            var s0, s1, s2;
            var key = peg$currPos * 151 + 109, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            if (input.charCodeAt(peg$currPos) === 9524) {
              s1 = peg$c187;
              peg$currPos++;
            } else {
              s1 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c188);
              }
            }
            if (s1 !== peg$FAILED) {
              s2 = peg$parseabovebelowAbove();
              if (s2 === peg$FAILED) {
                s2 = peg$parsesoperand();
              }
              if (s2 !== peg$FAILED) {
                peg$savedPos = s0;
                s1 = peg$c349(s2);
                s0 = s1;
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseabovebelowBelow() {
            var s0, s1, s2, s3;
            var key = peg$currPos * 151 + 110, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parsescriptbase();
            if (s1 !== peg$FAILED) {
              s2 = peg$parsebelow();
              if (s2 !== peg$FAILED) {
                s3 = peg$parse_();
                if (s3 === peg$FAILED) {
                  s3 = null;
                }
                if (s3 !== peg$FAILED) {
                  peg$savedPos = s0;
                  s1 = peg$c346(s1, s2);
                  s0 = s1;
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsebelow() {
            var s0, s1, s2;
            var key = peg$currPos * 151 + 111, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            if (input.charCodeAt(peg$currPos) === 9516) {
              s1 = peg$c185;
              peg$currPos++;
            } else {
              s1 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c186);
              }
            }
            if (s1 !== peg$FAILED) {
              s2 = peg$parseabovebelowBelow();
              if (s2 === peg$FAILED) {
                s2 = peg$parsesoperand();
              }
              if (s2 !== peg$FAILED) {
                peg$savedPos = s0;
                s1 = peg$c350(s2);
                s0 = s1;
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsescriptbase() {
            var s0, s1, s2, s3;
            var key = peg$currPos * 151 + 112, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            if (input.charCodeAt(peg$currPos) === 124) {
              s1 = peg$c351;
              peg$currPos++;
            } else {
              s1 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c352);
              }
            }
            if (s1 !== peg$FAILED) {
              peg$savedPos = s0;
              s1 = peg$c353();
            }
            s0 = s1;
            if (s0 === peg$FAILED) {
              s0 = peg$parsetext();
              if (s0 === peg$FAILED) {
                s0 = peg$currPos;
                s1 = peg$parseprimedbase();
                if (s1 !== peg$FAILED) {
                  s2 = peg$currPos;
                  peg$silentFails++;
                  s3 = peg$parseprime();
                  peg$silentFails--;
                  if (s3 === peg$FAILED) {
                    s2 = void 0;
                  } else {
                    peg$currPos = s2;
                    s2 = peg$FAILED;
                  }
                  if (s2 !== peg$FAILED) {
                    peg$savedPos = s0;
                    s1 = peg$c328(s1);
                    s0 = s1;
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
                if (s0 === peg$FAILED) {
                  s0 = peg$parseprimed();
                }
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsesoperand() {
            var s0, s1, s2, s3;
            var key = peg$currPos * 151 + 113, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = [];
            s1 = peg$parsesfactor();
            if (s1 !== peg$FAILED) {
              while (s1 !== peg$FAILED) {
                s0.push(s1);
                s1 = peg$parsesfactor();
              }
            } else {
              s0 = peg$FAILED;
            }
            if (s0 === peg$FAILED) {
              s0 = peg$currPos;
              s1 = peg$parsebasicOperator();
              if (s1 !== peg$FAILED) {
                s2 = [];
                s3 = peg$parsesfactor();
                if (s3 !== peg$FAILED) {
                  while (s3 !== peg$FAILED) {
                    s2.push(s3);
                    s3 = peg$parsesfactor();
                  }
                } else {
                  s2 = peg$FAILED;
                }
                if (s2 !== peg$FAILED) {
                  peg$savedPos = s0;
                  s1 = peg$c354(s1, s2);
                  s0 = s1;
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
              if (s0 === peg$FAILED) {
                s0 = peg$currPos;
                s1 = [];
                s2 = peg$parsebasicOperator();
                if (s2 !== peg$FAILED) {
                  while (s2 !== peg$FAILED) {
                    s1.push(s2);
                    s2 = peg$parsebasicOperator();
                  }
                } else {
                  s1 = peg$FAILED;
                }
                if (s1 !== peg$FAILED) {
                  peg$savedPos = s0;
                  s1 = peg$c355(s1);
                }
                s0 = s1;
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsesfactor() {
            var s0, s1, s2, s3;
            var key = peg$currPos * 151 + 114, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$parseenclosed();
            if (s0 === peg$FAILED) {
              s0 = peg$parsephantomSmash();
              if (s0 === peg$FAILED) {
                s0 = peg$parseabstractbox();
                if (s0 === peg$FAILED) {
                  s0 = peg$parsehbrack();
                  if (s0 === peg$FAILED) {
                    s0 = peg$parseintent();
                    if (s0 === peg$FAILED) {
                      s0 = peg$parseroot();
                      if (s0 === peg$FAILED) {
                        s0 = peg$parsefunction();
                        if (s0 === peg$FAILED) {
                          s0 = peg$parsetext();
                          if (s0 === peg$FAILED) {
                            s0 = peg$parsesizeOverride();
                            if (s0 === peg$FAILED) {
                              s0 = peg$parsecolored();
                              if (s0 === peg$FAILED) {
                                s0 = peg$parsecomment();
                                if (s0 === peg$FAILED) {
                                  s0 = peg$parsett();
                                  if (s0 === peg$FAILED) {
                                    s0 = peg$currPos;
                                    s1 = peg$parsescriptbase();
                                    if (s1 !== peg$FAILED) {
                                      s2 = peg$parsescriptU();
                                      if (s2 !== peg$FAILED) {
                                        peg$savedPos = s0;
                                        s1 = peg$c356(s1, s2);
                                        s0 = s1;
                                      } else {
                                        peg$currPos = s0;
                                        s0 = peg$FAILED;
                                      }
                                    } else {
                                      peg$currPos = s0;
                                      s0 = peg$FAILED;
                                    }
                                    if (s0 === peg$FAILED) {
                                      s0 = peg$currPos;
                                      s1 = peg$parseentity();
                                      if (s1 !== peg$FAILED) {
                                        s2 = peg$currPos;
                                        peg$silentFails++;
                                        if (input.charCodeAt(peg$currPos) === 39) {
                                          s3 = peg$c357;
                                          peg$currPos++;
                                        } else {
                                          s3 = peg$FAILED;
                                          if (peg$silentFails === 0) {
                                            peg$fail(peg$c358);
                                          }
                                        }
                                        if (s3 === peg$FAILED) {
                                          if (input.charCodeAt(peg$currPos) === 8242) {
                                            s3 = peg$c359;
                                            peg$currPos++;
                                          } else {
                                            s3 = peg$FAILED;
                                            if (peg$silentFails === 0) {
                                              peg$fail(peg$c360);
                                            }
                                          }
                                          if (s3 === peg$FAILED) {
                                            if (input.charCodeAt(peg$currPos) === 8243) {
                                              s3 = peg$c361;
                                              peg$currPos++;
                                            } else {
                                              s3 = peg$FAILED;
                                              if (peg$silentFails === 0) {
                                                peg$fail(peg$c362);
                                              }
                                            }
                                            if (s3 === peg$FAILED) {
                                              if (input.charCodeAt(peg$currPos) === 8244) {
                                                s3 = peg$c363;
                                                peg$currPos++;
                                              } else {
                                                s3 = peg$FAILED;
                                                if (peg$silentFails === 0) {
                                                  peg$fail(peg$c364);
                                                }
                                              }
                                              if (s3 === peg$FAILED) {
                                                if (input.charCodeAt(peg$currPos) === 8279) {
                                                  s3 = peg$c365;
                                                  peg$currPos++;
                                                } else {
                                                  s3 = peg$FAILED;
                                                  if (peg$silentFails === 0) {
                                                    peg$fail(peg$c366);
                                                  }
                                                }
                                                if (s3 === peg$FAILED) {
                                                  if (input.charCodeAt(peg$currPos) === 8252) {
                                                    s3 = peg$c367;
                                                    peg$currPos++;
                                                  } else {
                                                    s3 = peg$FAILED;
                                                    if (peg$silentFails === 0) {
                                                      peg$fail(peg$c368);
                                                    }
                                                  }
                                                  if (s3 === peg$FAILED) {
                                                    if (input.charCodeAt(peg$currPos) === 33) {
                                                      s3 = peg$c369;
                                                      peg$currPos++;
                                                    } else {
                                                      s3 = peg$FAILED;
                                                      if (peg$silentFails === 0) {
                                                        peg$fail(peg$c370);
                                                      }
                                                    }
                                                  }
                                                }
                                              }
                                            }
                                          }
                                        }
                                        peg$silentFails--;
                                        if (s3 === peg$FAILED) {
                                          s2 = void 0;
                                        } else {
                                          peg$currPos = s2;
                                          s2 = peg$FAILED;
                                        }
                                        if (s2 !== peg$FAILED) {
                                          peg$savedPos = s0;
                                          s1 = peg$c328(s1);
                                          s0 = s1;
                                        } else {
                                          peg$currPos = s0;
                                          s0 = peg$FAILED;
                                        }
                                      } else {
                                        peg$currPos = s0;
                                        s0 = peg$FAILED;
                                      }
                                      if (s0 === peg$FAILED) {
                                        s0 = peg$parseprimed();
                                        if (s0 === peg$FAILED) {
                                          s0 = peg$parsefactorial();
                                          if (s0 === peg$FAILED) {
                                            s0 = peg$currPos;
                                            if (input.charCodeAt(peg$currPos) === 8734) {
                                              s1 = peg$c77;
                                              peg$currPos++;
                                            } else {
                                              s1 = peg$FAILED;
                                              if (peg$silentFails === 0) {
                                                peg$fail(peg$c78);
                                              }
                                            }
                                            if (s1 !== peg$FAILED) {
                                              peg$savedPos = s0;
                                              s1 = peg$c371();
                                            }
                                            s0 = s1;
                                          }
                                        }
                                      }
                                    }
                                  }
                                }
                              }
                            }
                          }
                        }
                      }
                    }
                  }
                }
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseenclosed() {
            var s0, s1, s2, s3, s4, s5;
            var key = peg$currPos * 151 + 115, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            if (input.substr(peg$currPos, 2) === peg$c372) {
              s1 = peg$c372;
              peg$currPos += 2;
            } else {
              s1 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c373);
              }
            }
            if (s1 !== peg$FAILED) {
              s2 = peg$parsebitmask();
              if (s2 !== peg$FAILED) {
                if (input.charCodeAt(peg$currPos) === 38) {
                  s3 = peg$c91;
                  peg$currPos++;
                } else {
                  s3 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c92);
                  }
                }
                if (s3 !== peg$FAILED) {
                  s4 = peg$parseexp();
                  if (s4 !== peg$FAILED) {
                    if (input.charCodeAt(peg$currPos) === 41) {
                      s5 = peg$c272;
                      peg$currPos++;
                    } else {
                      s5 = peg$FAILED;
                      if (peg$silentFails === 0) {
                        peg$fail(peg$c273);
                      }
                    }
                    if (s5 !== peg$FAILED) {
                      peg$savedPos = s0;
                      s1 = peg$c374(s2, s4);
                      s0 = s1;
                    } else {
                      peg$currPos = s0;
                      s0 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            if (s0 === peg$FAILED) {
              s0 = peg$currPos;
              s1 = peg$parseopEnclosure();
              if (s1 !== peg$FAILED) {
                if (input.charCodeAt(peg$currPos) === 40) {
                  s2 = peg$c281;
                  peg$currPos++;
                } else {
                  s2 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c282);
                  }
                }
                if (s2 !== peg$FAILED) {
                  s3 = peg$parseexp();
                  if (s3 !== peg$FAILED) {
                    if (input.charCodeAt(peg$currPos) === 41) {
                      s4 = peg$c272;
                      peg$currPos++;
                    } else {
                      s4 = peg$FAILED;
                      if (peg$silentFails === 0) {
                        peg$fail(peg$c273);
                      }
                    }
                    if (s4 !== peg$FAILED) {
                      peg$savedPos = s0;
                      s1 = peg$c375(s1, s3);
                      s0 = s1;
                    } else {
                      peg$currPos = s0;
                      s0 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
              if (s0 === peg$FAILED) {
                s0 = peg$currPos;
                s1 = peg$parseopEnclosure();
                if (s1 !== peg$FAILED) {
                  s2 = peg$parseoperand();
                  if (s2 !== peg$FAILED) {
                    peg$savedPos = s0;
                    s1 = peg$c376(s1, s2);
                    s0 = s1;
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
                if (s0 === peg$FAILED) {
                  s0 = peg$currPos;
                  s1 = peg$parseopEnclosure();
                  if (s1 !== peg$FAILED) {
                    peg$savedPos = s0;
                    s1 = peg$c377(s1);
                  }
                  s0 = s1;
                  if (s0 === peg$FAILED) {
                    s0 = peg$currPos;
                    if (input.substr(peg$currPos, 2) === peg$c378) {
                      s1 = peg$c378;
                      peg$currPos += 2;
                    } else {
                      s1 = peg$FAILED;
                      if (peg$silentFails === 0) {
                        peg$fail(peg$c379);
                      }
                    }
                    if (s1 !== peg$FAILED) {
                      s2 = [];
                      s3 = peg$currPos;
                      s4 = peg$currPos;
                      peg$silentFails++;
                      if (input.charCodeAt(peg$currPos) === 41) {
                        s5 = peg$c272;
                        peg$currPos++;
                      } else {
                        s5 = peg$FAILED;
                        if (peg$silentFails === 0) {
                          peg$fail(peg$c273);
                        }
                      }
                      peg$silentFails--;
                      if (s5 === peg$FAILED) {
                        s4 = void 0;
                      } else {
                        peg$currPos = s4;
                        s4 = peg$FAILED;
                      }
                      if (s4 !== peg$FAILED) {
                        s5 = peg$parsechar();
                        if (s5 !== peg$FAILED) {
                          s4 = [s4, s5];
                          s3 = s4;
                        } else {
                          peg$currPos = s3;
                          s3 = peg$FAILED;
                        }
                      } else {
                        peg$currPos = s3;
                        s3 = peg$FAILED;
                      }
                      if (s3 !== peg$FAILED) {
                        while (s3 !== peg$FAILED) {
                          s2.push(s3);
                          s3 = peg$currPos;
                          s4 = peg$currPos;
                          peg$silentFails++;
                          if (input.charCodeAt(peg$currPos) === 41) {
                            s5 = peg$c272;
                            peg$currPos++;
                          } else {
                            s5 = peg$FAILED;
                            if (peg$silentFails === 0) {
                              peg$fail(peg$c273);
                            }
                          }
                          peg$silentFails--;
                          if (s5 === peg$FAILED) {
                            s4 = void 0;
                          } else {
                            peg$currPos = s4;
                            s4 = peg$FAILED;
                          }
                          if (s4 !== peg$FAILED) {
                            s5 = peg$parsechar();
                            if (s5 !== peg$FAILED) {
                              s4 = [s4, s5];
                              s3 = s4;
                            } else {
                              peg$currPos = s3;
                              s3 = peg$FAILED;
                            }
                          } else {
                            peg$currPos = s3;
                            s3 = peg$FAILED;
                          }
                        }
                      } else {
                        s2 = peg$FAILED;
                      }
                      if (s2 !== peg$FAILED) {
                        if (input.charCodeAt(peg$currPos) === 41) {
                          s3 = peg$c272;
                          peg$currPos++;
                        } else {
                          s3 = peg$FAILED;
                          if (peg$silentFails === 0) {
                            peg$fail(peg$c273);
                          }
                        }
                        if (s3 !== peg$FAILED) {
                          peg$savedPos = s0;
                          s1 = peg$c380(s2);
                          s0 = s1;
                        } else {
                          peg$currPos = s0;
                          s0 = peg$FAILED;
                        }
                      } else {
                        peg$currPos = s0;
                        s0 = peg$FAILED;
                      }
                    } else {
                      peg$currPos = s0;
                      s0 = peg$FAILED;
                    }
                    if (s0 === peg$FAILED) {
                      s0 = peg$currPos;
                      if (input.charCodeAt(peg$currPos) === 9025) {
                        s1 = peg$c381;
                        peg$currPos++;
                      } else {
                        s1 = peg$FAILED;
                        if (peg$silentFails === 0) {
                          peg$fail(peg$c382);
                        }
                      }
                      if (s1 !== peg$FAILED) {
                        s2 = peg$parseexp();
                        if (s2 !== peg$FAILED) {
                          if (input.charCodeAt(peg$currPos) === 38) {
                            s3 = peg$c91;
                            peg$currPos++;
                          } else {
                            s3 = peg$FAILED;
                            if (peg$silentFails === 0) {
                              peg$fail(peg$c92);
                            }
                          }
                          if (s3 !== peg$FAILED) {
                            s4 = peg$parseexp();
                            if (s4 !== peg$FAILED) {
                              if (input.charCodeAt(peg$currPos) === 12311) {
                                s5 = peg$c383;
                                peg$currPos++;
                              } else {
                                s5 = peg$FAILED;
                                if (peg$silentFails === 0) {
                                  peg$fail(peg$c384);
                                }
                              }
                              if (s5 !== peg$FAILED) {
                                peg$savedPos = s0;
                                s1 = peg$c385(s2, s4);
                                s0 = s1;
                              } else {
                                peg$currPos = s0;
                                s0 = peg$FAILED;
                              }
                            } else {
                              peg$currPos = s0;
                              s0 = peg$FAILED;
                            }
                          } else {
                            peg$currPos = s0;
                            s0 = peg$FAILED;
                          }
                        } else {
                          peg$currPos = s0;
                          s0 = peg$FAILED;
                        }
                      } else {
                        peg$currPos = s0;
                        s0 = peg$FAILED;
                      }
                      if (s0 === peg$FAILED) {
                        s0 = peg$currPos;
                        if (input.charCodeAt(peg$currPos) === 9373) {
                          s1 = peg$c386;
                          peg$currPos++;
                        } else {
                          s1 = peg$FAILED;
                          if (peg$silentFails === 0) {
                            peg$fail(peg$c387);
                          }
                        }
                        if (s1 !== peg$FAILED) {
                          s2 = peg$parseexp();
                          if (s2 !== peg$FAILED) {
                            if (input.charCodeAt(peg$currPos) === 38) {
                              s3 = peg$c91;
                              peg$currPos++;
                            } else {
                              s3 = peg$FAILED;
                              if (peg$silentFails === 0) {
                                peg$fail(peg$c92);
                              }
                            }
                            if (s3 !== peg$FAILED) {
                              s4 = peg$parseexp();
                              if (s4 !== peg$FAILED) {
                                if (input.charCodeAt(peg$currPos) === 12311) {
                                  s5 = peg$c383;
                                  peg$currPos++;
                                } else {
                                  s5 = peg$FAILED;
                                  if (peg$silentFails === 0) {
                                    peg$fail(peg$c384);
                                  }
                                }
                                if (s5 !== peg$FAILED) {
                                  peg$savedPos = s0;
                                  s1 = peg$c388(s2, s4);
                                  s0 = s1;
                                } else {
                                  peg$currPos = s0;
                                  s0 = peg$FAILED;
                                }
                              } else {
                                peg$currPos = s0;
                                s0 = peg$FAILED;
                              }
                            } else {
                              peg$currPos = s0;
                              s0 = peg$FAILED;
                            }
                          } else {
                            peg$currPos = s0;
                            s0 = peg$FAILED;
                          }
                        } else {
                          peg$currPos = s0;
                          s0 = peg$FAILED;
                        }
                        if (s0 === peg$FAILED) {
                          s0 = peg$currPos;
                          s1 = peg$parseopSelection();
                          if (s1 !== peg$FAILED) {
                            if (input.charCodeAt(peg$currPos) === 40) {
                              s2 = peg$c281;
                              peg$currPos++;
                            } else {
                              s2 = peg$FAILED;
                              if (peg$silentFails === 0) {
                                peg$fail(peg$c282);
                              }
                            }
                            if (s2 !== peg$FAILED) {
                              s3 = peg$parseexp();
                              if (s3 === peg$FAILED) {
                                s3 = null;
                              }
                              if (s3 !== peg$FAILED) {
                                if (input.charCodeAt(peg$currPos) === 41) {
                                  s4 = peg$c272;
                                  peg$currPos++;
                                } else {
                                  s4 = peg$FAILED;
                                  if (peg$silentFails === 0) {
                                    peg$fail(peg$c273);
                                  }
                                }
                                if (s4 !== peg$FAILED) {
                                  s5 = peg$parseopSubSupEtc();
                                  if (s5 === peg$FAILED) {
                                    s5 = null;
                                  }
                                  if (s5 !== peg$FAILED) {
                                    peg$savedPos = s0;
                                    s1 = peg$c389(s1, s3, s5);
                                    s0 = s1;
                                  } else {
                                    peg$currPos = s0;
                                    s0 = peg$FAILED;
                                  }
                                } else {
                                  peg$currPos = s0;
                                  s0 = peg$FAILED;
                                }
                              } else {
                                peg$currPos = s0;
                                s0 = peg$FAILED;
                              }
                            } else {
                              peg$currPos = s0;
                              s0 = peg$FAILED;
                            }
                          } else {
                            peg$currPos = s0;
                            s0 = peg$FAILED;
                          }
                        }
                      }
                    }
                  }
                }
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseabstractbox() {
            var s0, s1, s2, s3, s4, s5, s6;
            var key = peg$currPos * 151 + 116, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parseopAbstractBox();
            if (s1 !== peg$FAILED) {
              if (input.charCodeAt(peg$currPos) === 40) {
                s2 = peg$c281;
                peg$currPos++;
              } else {
                s2 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c282);
                }
              }
              if (s2 !== peg$FAILED) {
                s3 = peg$parsebitmask();
                if (s3 !== peg$FAILED) {
                  if (input.charCodeAt(peg$currPos) === 38) {
                    s4 = peg$c91;
                    peg$currPos++;
                  } else {
                    s4 = peg$FAILED;
                    if (peg$silentFails === 0) {
                      peg$fail(peg$c92);
                    }
                  }
                  if (s4 !== peg$FAILED) {
                    s5 = peg$parseexp();
                    if (s5 !== peg$FAILED) {
                      if (input.charCodeAt(peg$currPos) === 41) {
                        s6 = peg$c272;
                        peg$currPos++;
                      } else {
                        s6 = peg$FAILED;
                        if (peg$silentFails === 0) {
                          peg$fail(peg$c273);
                        }
                      }
                      if (s6 !== peg$FAILED) {
                        peg$savedPos = s0;
                        s1 = peg$c390(s3, s5);
                        s0 = s1;
                      } else {
                        peg$currPos = s0;
                        s0 = peg$FAILED;
                      }
                    } else {
                      peg$currPos = s0;
                      s0 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsehbrack() {
            var s0, s1, s2;
            var key = peg$currPos * 151 + 117, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parseopHbracket();
            if (s1 !== peg$FAILED) {
              s2 = peg$parseoperand();
              if (s2 !== peg$FAILED) {
                peg$savedPos = s0;
                s1 = peg$c391(s1, s2);
                s0 = s1;
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseintent() {
            var s0, s1, s2, s3, s4, s5;
            var key = peg$currPos * 151 + 118, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            if (input.substr(peg$currPos, 2) === peg$c392) {
              s1 = peg$c392;
              peg$currPos += 2;
            } else {
              s1 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c393);
              }
            }
            if (s1 !== peg$FAILED) {
              s2 = peg$parsetext();
              if (s2 !== peg$FAILED) {
                s3 = peg$parse__();
                if (s3 === peg$FAILED) {
                  s3 = null;
                }
                if (s3 !== peg$FAILED) {
                  s4 = peg$parseexp();
                  if (s4 !== peg$FAILED) {
                    if (input.charCodeAt(peg$currPos) === 41) {
                      s5 = peg$c272;
                      peg$currPos++;
                    } else {
                      s5 = peg$FAILED;
                      if (peg$silentFails === 0) {
                        peg$fail(peg$c273);
                      }
                    }
                    if (s5 !== peg$FAILED) {
                      peg$savedPos = s0;
                      s1 = peg$c394(s2, s4);
                      s0 = s1;
                    } else {
                      peg$currPos = s0;
                      s0 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseroot() {
            var s0, s1, s2, s3, s4, s5;
            var key = peg$currPos * 151 + 119, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            if (input.substr(peg$currPos, 2) === peg$c395) {
              s1 = peg$c395;
              peg$currPos += 2;
            } else {
              s1 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c396);
              }
            }
            if (s1 !== peg$FAILED) {
              s2 = peg$parseexp();
              if (s2 !== peg$FAILED) {
                if (input.charCodeAt(peg$currPos) === 38) {
                  s3 = peg$c91;
                  peg$currPos++;
                } else {
                  s3 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c92);
                  }
                }
                if (s3 !== peg$FAILED) {
                  s4 = peg$parseexp();
                  if (s4 !== peg$FAILED) {
                    if (input.charCodeAt(peg$currPos) === 41) {
                      s5 = peg$c272;
                      peg$currPos++;
                    } else {
                      s5 = peg$FAILED;
                      if (peg$silentFails === 0) {
                        peg$fail(peg$c273);
                      }
                    }
                    if (s5 !== peg$FAILED) {
                      peg$savedPos = s0;
                      s1 = peg$c397(s2, s4);
                      s0 = s1;
                    } else {
                      peg$currPos = s0;
                      s0 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            if (s0 === peg$FAILED) {
              s0 = peg$currPos;
              if (input.charCodeAt(peg$currPos) === 8730) {
                s1 = peg$c167;
                peg$currPos++;
              } else {
                s1 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c168);
                }
              }
              if (s1 === peg$FAILED) {
                if (input.charCodeAt(peg$currPos) === 9389) {
                  s1 = peg$c398;
                  peg$currPos++;
                } else {
                  s1 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c399);
                  }
                }
              }
              if (s1 !== peg$FAILED) {
                s2 = peg$parseexp();
                if (s2 !== peg$FAILED) {
                  s3 = peg$parseopNaryand();
                  if (s3 !== peg$FAILED) {
                    s4 = peg$parseoperand();
                    if (s4 !== peg$FAILED) {
                      peg$savedPos = s0;
                      s1 = peg$c400(s2, s4);
                      s0 = s1;
                    } else {
                      peg$currPos = s0;
                      s0 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
              if (s0 === peg$FAILED) {
                s0 = peg$currPos;
                if (input.charCodeAt(peg$currPos) === 8730) {
                  s1 = peg$c167;
                  peg$currPos++;
                } else {
                  s1 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c168);
                  }
                }
                if (s1 !== peg$FAILED) {
                  s2 = peg$parseoperand();
                  if (s2 !== peg$FAILED) {
                    peg$savedPos = s0;
                    s1 = peg$c401(s2);
                    s0 = s1;
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
                if (s0 === peg$FAILED) {
                  s0 = peg$currPos;
                  if (input.charCodeAt(peg$currPos) === 8731) {
                    s1 = peg$c169;
                    peg$currPos++;
                  } else {
                    s1 = peg$FAILED;
                    if (peg$silentFails === 0) {
                      peg$fail(peg$c170);
                    }
                  }
                  if (s1 !== peg$FAILED) {
                    s2 = peg$parseoperand();
                    if (s2 !== peg$FAILED) {
                      peg$savedPos = s0;
                      s1 = peg$c402(s2);
                      s0 = s1;
                    } else {
                      peg$currPos = s0;
                      s0 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                  if (s0 === peg$FAILED) {
                    s0 = peg$currPos;
                    if (input.charCodeAt(peg$currPos) === 8732) {
                      s1 = peg$c171;
                      peg$currPos++;
                    } else {
                      s1 = peg$FAILED;
                      if (peg$silentFails === 0) {
                        peg$fail(peg$c172);
                      }
                    }
                    if (s1 !== peg$FAILED) {
                      s2 = peg$parseoperand();
                      if (s2 !== peg$FAILED) {
                        peg$savedPos = s0;
                        s1 = peg$c403(s2);
                        s0 = s1;
                      } else {
                        peg$currPos = s0;
                        s0 = peg$FAILED;
                      }
                    } else {
                      peg$currPos = s0;
                      s0 = peg$FAILED;
                    }
                    if (s0 === peg$FAILED) {
                      s0 = peg$currPos;
                      s1 = peg$parseopRoot();
                      if (s1 !== peg$FAILED) {
                        peg$savedPos = s0;
                        s1 = peg$c404(s1);
                      }
                      s0 = s1;
                    }
                  }
                }
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsefunction() {
            var s0, s1, s2, s3, s4, s5, s6, s7;
            var key = peg$currPos * 151 + 120, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parsefunctionName();
            if (s1 !== peg$FAILED) {
              s2 = peg$parse__();
              if (s2 === peg$FAILED) {
                s2 = null;
              }
              if (s2 !== peg$FAILED) {
                if (input.charCodeAt(peg$currPos) === 8289) {
                  s3 = peg$c324;
                  peg$currPos++;
                } else {
                  s3 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c325);
                  }
                }
                if (s3 === peg$FAILED) {
                  s3 = peg$parseopNaryand();
                }
                if (s3 === peg$FAILED) {
                  s3 = null;
                }
                if (s3 !== peg$FAILED) {
                  s4 = peg$parsescript();
                  if (s4 === peg$FAILED) {
                    s4 = null;
                  }
                  if (s4 !== peg$FAILED) {
                    s5 = peg$parse__();
                    if (s5 === peg$FAILED) {
                      s5 = null;
                    }
                    if (s5 !== peg$FAILED) {
                      s6 = peg$parseoperand();
                      if (s6 !== peg$FAILED) {
                        s7 = peg$parse_();
                        if (s7 === peg$FAILED) {
                          s7 = null;
                        }
                        if (s7 !== peg$FAILED) {
                          peg$savedPos = s0;
                          s1 = peg$c405(s1, s4, s6);
                          s0 = s1;
                        } else {
                          peg$currPos = s0;
                          s0 = peg$FAILED;
                        }
                      } else {
                        peg$currPos = s0;
                        s0 = peg$FAILED;
                      }
                    } else {
                      peg$currPos = s0;
                      s0 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            if (s0 === peg$FAILED) {
              s0 = peg$currPos;
              s1 = peg$parsefunctionName();
              if (s1 !== peg$FAILED) {
                s2 = peg$parse__();
                if (s2 === peg$FAILED) {
                  s2 = null;
                }
                if (s2 !== peg$FAILED) {
                  s3 = peg$parseoperand();
                  if (s3 !== peg$FAILED) {
                    s4 = peg$parse_();
                    if (s4 === peg$FAILED) {
                      s4 = null;
                    }
                    if (s4 !== peg$FAILED) {
                      peg$savedPos = s0;
                      s1 = peg$c406(s1, s3);
                      s0 = s1;
                    } else {
                      peg$currPos = s0;
                      s0 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsearctrigName() {
            var s0, s1, s2;
            var key = peg$currPos * 151 + 121, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            if (input.substr(peg$currPos, 6) === peg$c407) {
              s1 = peg$c407;
              peg$currPos += 6;
            } else {
              s1 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c408);
              }
            }
            if (s1 === peg$FAILED) {
              if (input.substr(peg$currPos, 6) === peg$c409) {
                s1 = peg$c409;
                peg$currPos += 6;
              } else {
                s1 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c410);
                }
              }
              if (s1 === peg$FAILED) {
                if (input.substr(peg$currPos, 6) === peg$c411) {
                  s1 = peg$c411;
                  peg$currPos += 6;
                } else {
                  s1 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c412);
                  }
                }
                if (s1 === peg$FAILED) {
                  if (input.substr(peg$currPos, 6) === peg$c413) {
                    s1 = peg$c413;
                    peg$currPos += 6;
                  } else {
                    s1 = peg$FAILED;
                    if (peg$silentFails === 0) {
                      peg$fail(peg$c414);
                    }
                  }
                  if (s1 === peg$FAILED) {
                    if (input.substr(peg$currPos, 6) === peg$c415) {
                      s1 = peg$c415;
                      peg$currPos += 6;
                    } else {
                      s1 = peg$FAILED;
                      if (peg$silentFails === 0) {
                        peg$fail(peg$c416);
                      }
                    }
                    if (s1 === peg$FAILED) {
                      if (input.substr(peg$currPos, 6) === peg$c417) {
                        s1 = peg$c417;
                        peg$currPos += 6;
                      } else {
                        s1 = peg$FAILED;
                        if (peg$silentFails === 0) {
                          peg$fail(peg$c418);
                        }
                      }
                    }
                  }
                }
              }
            }
            if (s1 !== peg$FAILED) {
              if (input.charCodeAt(peg$currPos) === 104) {
                s2 = peg$c316;
                peg$currPos++;
              } else {
                s2 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c317);
                }
              }
              if (s2 === peg$FAILED) {
                s2 = null;
              }
              if (s2 !== peg$FAILED) {
                s1 = [s1, s2];
                s0 = s1;
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsefunctionName() {
            var s0, s1, s2;
            var key = peg$currPos * 151 + 122, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$parsetrigName();
            if (s0 === peg$FAILED) {
              s0 = peg$parsearctrigName();
              if (s0 === peg$FAILED) {
                s0 = peg$parselimName();
                if (s0 === peg$FAILED) {
                  if (input.substr(peg$currPos, 3) === peg$c419) {
                    s0 = peg$c419;
                    peg$currPos += 3;
                  } else {
                    s0 = peg$FAILED;
                    if (peg$silentFails === 0) {
                      peg$fail(peg$c420);
                    }
                  }
                  if (s0 === peg$FAILED) {
                    if (input.substr(peg$currPos, 3) === peg$c421) {
                      s0 = peg$c421;
                      peg$currPos += 3;
                    } else {
                      s0 = peg$FAILED;
                      if (peg$silentFails === 0) {
                        peg$fail(peg$c422);
                      }
                    }
                    if (s0 === peg$FAILED) {
                      if (input.substr(peg$currPos, 3) === peg$c423) {
                        s0 = peg$c423;
                        peg$currPos += 3;
                      } else {
                        s0 = peg$FAILED;
                        if (peg$silentFails === 0) {
                          peg$fail(peg$c424);
                        }
                      }
                      if (s0 === peg$FAILED) {
                        if (input.substr(peg$currPos, 3) === peg$c425) {
                          s0 = peg$c425;
                          peg$currPos += 3;
                        } else {
                          s0 = peg$FAILED;
                          if (peg$silentFails === 0) {
                            peg$fail(peg$c426);
                          }
                        }
                        if (s0 === peg$FAILED) {
                          if (input.substr(peg$currPos, 3) === peg$c427) {
                            s0 = peg$c427;
                            peg$currPos += 3;
                          } else {
                            s0 = peg$FAILED;
                            if (peg$silentFails === 0) {
                              peg$fail(peg$c428);
                            }
                          }
                          if (s0 === peg$FAILED) {
                            if (input.substr(peg$currPos, 3) === peg$c429) {
                              s0 = peg$c429;
                              peg$currPos += 3;
                            } else {
                              s0 = peg$FAILED;
                              if (peg$silentFails === 0) {
                                peg$fail(peg$c430);
                              }
                            }
                            if (s0 === peg$FAILED) {
                              if (input.substr(peg$currPos, 3) === peg$c431) {
                                s0 = peg$c431;
                                peg$currPos += 3;
                              } else {
                                s0 = peg$FAILED;
                                if (peg$silentFails === 0) {
                                  peg$fail(peg$c432);
                                }
                              }
                              if (s0 === peg$FAILED) {
                                if (input.substr(peg$currPos, 3) === peg$c433) {
                                  s0 = peg$c433;
                                  peg$currPos += 3;
                                } else {
                                  s0 = peg$FAILED;
                                  if (peg$silentFails === 0) {
                                    peg$fail(peg$c434);
                                  }
                                }
                                if (s0 === peg$FAILED) {
                                  if (input.substr(peg$currPos, 3) === peg$c435) {
                                    s0 = peg$c435;
                                    peg$currPos += 3;
                                  } else {
                                    s0 = peg$FAILED;
                                    if (peg$silentFails === 0) {
                                      peg$fail(peg$c436);
                                    }
                                  }
                                  if (s0 === peg$FAILED) {
                                    if (input.substr(peg$currPos, 3) === peg$c437) {
                                      s0 = peg$c437;
                                      peg$currPos += 3;
                                    } else {
                                      s0 = peg$FAILED;
                                      if (peg$silentFails === 0) {
                                        peg$fail(peg$c438);
                                      }
                                    }
                                    if (s0 === peg$FAILED) {
                                      if (input.substr(peg$currPos, 2) === peg$c439) {
                                        s0 = peg$c439;
                                        peg$currPos += 2;
                                      } else {
                                        s0 = peg$FAILED;
                                        if (peg$silentFails === 0) {
                                          peg$fail(peg$c440);
                                        }
                                      }
                                      if (s0 === peg$FAILED) {
                                        if (input.substr(peg$currPos, 3) === peg$c441) {
                                          s0 = peg$c441;
                                          peg$currPos += 3;
                                        } else {
                                          s0 = peg$FAILED;
                                          if (peg$silentFails === 0) {
                                            peg$fail(peg$c442);
                                          }
                                        }
                                        if (s0 === peg$FAILED) {
                                          if (input.substr(peg$currPos, 2) === peg$c443) {
                                            s0 = peg$c443;
                                            peg$currPos += 2;
                                          } else {
                                            s0 = peg$FAILED;
                                            if (peg$silentFails === 0) {
                                              peg$fail(peg$c444);
                                            }
                                          }
                                          if (s0 === peg$FAILED) {
                                            if (input.substr(peg$currPos, 3) === peg$c445) {
                                              s0 = peg$c445;
                                              peg$currPos += 3;
                                            } else {
                                              s0 = peg$FAILED;
                                              if (peg$silentFails === 0) {
                                                peg$fail(peg$c446);
                                              }
                                            }
                                            if (s0 === peg$FAILED) {
                                              if (input.substr(peg$currPos, 3) === peg$c447) {
                                                s0 = peg$c447;
                                                peg$currPos += 3;
                                              } else {
                                                s0 = peg$FAILED;
                                                if (peg$silentFails === 0) {
                                                  peg$fail(peg$c448);
                                                }
                                              }
                                              if (s0 === peg$FAILED) {
                                                if (input.substr(peg$currPos, 3) === peg$c449) {
                                                  s0 = peg$c449;
                                                  peg$currPos += 3;
                                                } else {
                                                  s0 = peg$FAILED;
                                                  if (peg$silentFails === 0) {
                                                    peg$fail(peg$c450);
                                                  }
                                                }
                                                if (s0 === peg$FAILED) {
                                                  if (input.substr(peg$currPos, 2) === peg$c451) {
                                                    s0 = peg$c451;
                                                    peg$currPos += 2;
                                                  } else {
                                                    s0 = peg$FAILED;
                                                    if (peg$silentFails === 0) {
                                                      peg$fail(peg$c452);
                                                    }
                                                  }
                                                  if (s0 === peg$FAILED) {
                                                    if (input.substr(peg$currPos, 2) === peg$c453) {
                                                      s0 = peg$c453;
                                                      peg$currPos += 2;
                                                    } else {
                                                      s0 = peg$FAILED;
                                                      if (peg$silentFails === 0) {
                                                        peg$fail(peg$c454);
                                                      }
                                                    }
                                                    if (s0 === peg$FAILED) {
                                                      if (input.substr(peg$currPos, 3) === peg$c455) {
                                                        s0 = peg$c455;
                                                        peg$currPos += 3;
                                                      } else {
                                                        s0 = peg$FAILED;
                                                        if (peg$silentFails === 0) {
                                                          peg$fail(peg$c456);
                                                        }
                                                      }
                                                      if (s0 === peg$FAILED) {
                                                        if (input.substr(peg$currPos, 2) === peg$c457) {
                                                          s0 = peg$c457;
                                                          peg$currPos += 2;
                                                        } else {
                                                          s0 = peg$FAILED;
                                                          if (peg$silentFails === 0) {
                                                            peg$fail(peg$c458);
                                                          }
                                                        }
                                                        if (s0 === peg$FAILED) {
                                                          if (input.substr(peg$currPos, 3) === peg$c459) {
                                                            s0 = peg$c459;
                                                            peg$currPos += 3;
                                                          } else {
                                                            s0 = peg$FAILED;
                                                            if (peg$silentFails === 0) {
                                                              peg$fail(peg$c460);
                                                            }
                                                          }
                                                          if (s0 === peg$FAILED) {
                                                            if (input.substr(peg$currPos, 3) === peg$c461) {
                                                              s0 = peg$c461;
                                                              peg$currPos += 3;
                                                            } else {
                                                              s0 = peg$FAILED;
                                                              if (peg$silentFails === 0) {
                                                                peg$fail(peg$c462);
                                                              }
                                                            }
                                                            if (s0 === peg$FAILED) {
                                                              if (input.substr(peg$currPos, 3) === peg$c463) {
                                                                s0 = peg$c463;
                                                                peg$currPos += 3;
                                                              } else {
                                                                s0 = peg$FAILED;
                                                                if (peg$silentFails === 0) {
                                                                  peg$fail(peg$c464);
                                                                }
                                                              }
                                                              if (s0 === peg$FAILED) {
                                                                if (input.substr(peg$currPos, 7) === peg$c465) {
                                                                  s0 = peg$c465;
                                                                  peg$currPos += 7;
                                                                } else {
                                                                  s0 = peg$FAILED;
                                                                  if (peg$silentFails === 0) {
                                                                    peg$fail(peg$c466);
                                                                  }
                                                                }
                                                                if (s0 === peg$FAILED) {
                                                                  if (input.substr(peg$currPos, 7) === peg$c467) {
                                                                    s0 = peg$c467;
                                                                    peg$currPos += 7;
                                                                  } else {
                                                                    s0 = peg$FAILED;
                                                                    if (peg$silentFails === 0) {
                                                                      peg$fail(peg$c468);
                                                                    }
                                                                  }
                                                                  if (s0 === peg$FAILED) {
                                                                    s0 = peg$currPos;
                                                                    s1 = [];
                                                                    s2 = peg$parse\u03B1n();
                                                                    if (s2 !== peg$FAILED) {
                                                                      while (s2 !== peg$FAILED) {
                                                                        s1.push(s2);
                                                                        s2 = peg$parse\u03B1n();
                                                                      }
                                                                    } else {
                                                                      s1 = peg$FAILED;
                                                                    }
                                                                    if (s1 !== peg$FAILED) {
                                                                      if (input.charCodeAt(peg$currPos) === 8289) {
                                                                        s2 = peg$c324;
                                                                        peg$currPos++;
                                                                      } else {
                                                                        s2 = peg$FAILED;
                                                                        if (peg$silentFails === 0) {
                                                                          peg$fail(peg$c325);
                                                                        }
                                                                      }
                                                                      if (s2 !== peg$FAILED) {
                                                                        s1 = [s1, s2];
                                                                        s0 = s1;
                                                                      } else {
                                                                        peg$currPos = s0;
                                                                        s0 = peg$FAILED;
                                                                      }
                                                                    } else {
                                                                      peg$currPos = s0;
                                                                      s0 = peg$FAILED;
                                                                    }
                                                                  }
                                                                }
                                                              }
                                                            }
                                                          }
                                                        }
                                                      }
                                                    }
                                                  }
                                                }
                                              }
                                            }
                                          }
                                        }
                                      }
                                    }
                                  }
                                }
                              }
                            }
                          }
                        }
                      }
                    }
                  }
                }
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsetext() {
            var s0, s1, s2, s3, s4, s5;
            var key = peg$currPos * 151 + 123, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            if (input.charCodeAt(peg$currPos) === 34) {
              s1 = peg$c219;
              peg$currPos++;
            } else {
              s1 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c220);
              }
            }
            if (s1 !== peg$FAILED) {
              s2 = [];
              if (input.substr(peg$currPos, 2) === peg$c469) {
                s3 = peg$c469;
                peg$currPos += 2;
              } else {
                s3 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c470);
                }
              }
              if (s3 === peg$FAILED) {
                s3 = peg$currPos;
                s4 = peg$currPos;
                peg$silentFails++;
                if (input.charCodeAt(peg$currPos) === 34) {
                  s5 = peg$c219;
                  peg$currPos++;
                } else {
                  s5 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c220);
                  }
                }
                peg$silentFails--;
                if (s5 === peg$FAILED) {
                  s4 = void 0;
                } else {
                  peg$currPos = s4;
                  s4 = peg$FAILED;
                }
                if (s4 !== peg$FAILED) {
                  s5 = peg$parsechar();
                  if (s5 !== peg$FAILED) {
                    s4 = [s4, s5];
                    s3 = s4;
                  } else {
                    peg$currPos = s3;
                    s3 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s3;
                  s3 = peg$FAILED;
                }
              }
              if (s3 !== peg$FAILED) {
                while (s3 !== peg$FAILED) {
                  s2.push(s3);
                  if (input.substr(peg$currPos, 2) === peg$c469) {
                    s3 = peg$c469;
                    peg$currPos += 2;
                  } else {
                    s3 = peg$FAILED;
                    if (peg$silentFails === 0) {
                      peg$fail(peg$c470);
                    }
                  }
                  if (s3 === peg$FAILED) {
                    s3 = peg$currPos;
                    s4 = peg$currPos;
                    peg$silentFails++;
                    if (input.charCodeAt(peg$currPos) === 34) {
                      s5 = peg$c219;
                      peg$currPos++;
                    } else {
                      s5 = peg$FAILED;
                      if (peg$silentFails === 0) {
                        peg$fail(peg$c220);
                      }
                    }
                    peg$silentFails--;
                    if (s5 === peg$FAILED) {
                      s4 = void 0;
                    } else {
                      peg$currPos = s4;
                      s4 = peg$FAILED;
                    }
                    if (s4 !== peg$FAILED) {
                      s5 = peg$parsechar();
                      if (s5 !== peg$FAILED) {
                        s4 = [s4, s5];
                        s3 = s4;
                      } else {
                        peg$currPos = s3;
                        s3 = peg$FAILED;
                      }
                    } else {
                      peg$currPos = s3;
                      s3 = peg$FAILED;
                    }
                  }
                }
              } else {
                s2 = peg$FAILED;
              }
              if (s2 !== peg$FAILED) {
                if (input.charCodeAt(peg$currPos) === 34) {
                  s3 = peg$c219;
                  peg$currPos++;
                } else {
                  s3 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c220);
                  }
                }
                if (s3 !== peg$FAILED) {
                  peg$savedPos = s0;
                  s1 = peg$c471(s2);
                  s0 = s1;
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsesizeOverride() {
            var s0, s1, s2, s3;
            var key = peg$currPos * 151 + 124, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parseopSizeOverride();
            if (s1 !== peg$FAILED) {
              if (peg$c472.test(input.charAt(peg$currPos))) {
                s2 = input.charAt(peg$currPos);
                peg$currPos++;
              } else {
                s2 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c473);
                }
              }
              if (s2 !== peg$FAILED) {
                s3 = peg$parseoperand();
                if (s3 === peg$FAILED) {
                  s3 = peg$parsebasicOperator();
                }
                if (s3 !== peg$FAILED) {
                  peg$savedPos = s0;
                  s1 = peg$c474(s2, s3);
                  s0 = s1;
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsecolored() {
            var s0, s1, s2, s3, s4, s5, s6;
            var key = peg$currPos * 151 + 125, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parseopColor();
            if (s1 !== peg$FAILED) {
              if (input.charCodeAt(peg$currPos) === 40) {
                s2 = peg$c281;
                peg$currPos++;
              } else {
                s2 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c282);
                }
              }
              if (s2 !== peg$FAILED) {
                s3 = peg$parsecolor();
                if (s3 !== peg$FAILED) {
                  if (input.charCodeAt(peg$currPos) === 38) {
                    s4 = peg$c91;
                    peg$currPos++;
                  } else {
                    s4 = peg$FAILED;
                    if (peg$silentFails === 0) {
                      peg$fail(peg$c92);
                    }
                  }
                  if (s4 !== peg$FAILED) {
                    s5 = peg$parseexp();
                    if (s5 !== peg$FAILED) {
                      if (input.charCodeAt(peg$currPos) === 41) {
                        s6 = peg$c272;
                        peg$currPos++;
                      } else {
                        s6 = peg$FAILED;
                        if (peg$silentFails === 0) {
                          peg$fail(peg$c273);
                        }
                      }
                      if (s6 !== peg$FAILED) {
                        peg$savedPos = s0;
                        s1 = peg$c475(s3, s5);
                        s0 = s1;
                      } else {
                        peg$currPos = s0;
                        s0 = peg$FAILED;
                      }
                    } else {
                      peg$currPos = s0;
                      s0 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            if (s0 === peg$FAILED) {
              s0 = peg$currPos;
              s1 = peg$parseopBgColor();
              if (s1 !== peg$FAILED) {
                if (input.charCodeAt(peg$currPos) === 40) {
                  s2 = peg$c281;
                  peg$currPos++;
                } else {
                  s2 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c282);
                  }
                }
                if (s2 !== peg$FAILED) {
                  s3 = peg$parsecolor();
                  if (s3 !== peg$FAILED) {
                    if (input.charCodeAt(peg$currPos) === 38) {
                      s4 = peg$c91;
                      peg$currPos++;
                    } else {
                      s4 = peg$FAILED;
                      if (peg$silentFails === 0) {
                        peg$fail(peg$c92);
                      }
                    }
                    if (s4 !== peg$FAILED) {
                      s5 = peg$parseexp();
                      if (s5 !== peg$FAILED) {
                        if (input.charCodeAt(peg$currPos) === 41) {
                          s6 = peg$c272;
                          peg$currPos++;
                        } else {
                          s6 = peg$FAILED;
                          if (peg$silentFails === 0) {
                            peg$fail(peg$c273);
                          }
                        }
                        if (s6 !== peg$FAILED) {
                          peg$savedPos = s0;
                          s1 = peg$c476(s3, s5);
                          s0 = s1;
                        } else {
                          peg$currPos = s0;
                          s0 = peg$FAILED;
                        }
                      } else {
                        peg$currPos = s0;
                        s0 = peg$FAILED;
                      }
                    } else {
                      peg$currPos = s0;
                      s0 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsecolor() {
            var s0, s1, s2, s3, s4;
            var key = peg$currPos * 151 + 126, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = [];
            s2 = peg$currPos;
            s3 = peg$currPos;
            peg$silentFails++;
            if (input.charCodeAt(peg$currPos) === 38) {
              s4 = peg$c91;
              peg$currPos++;
            } else {
              s4 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c92);
              }
            }
            peg$silentFails--;
            if (s4 === peg$FAILED) {
              s3 = void 0;
            } else {
              peg$currPos = s3;
              s3 = peg$FAILED;
            }
            if (s3 !== peg$FAILED) {
              s4 = peg$parsechar();
              if (s4 !== peg$FAILED) {
                s3 = [s3, s4];
                s2 = s3;
              } else {
                peg$currPos = s2;
                s2 = peg$FAILED;
              }
            } else {
              peg$currPos = s2;
              s2 = peg$FAILED;
            }
            if (s2 !== peg$FAILED) {
              while (s2 !== peg$FAILED) {
                s1.push(s2);
                s2 = peg$currPos;
                s3 = peg$currPos;
                peg$silentFails++;
                if (input.charCodeAt(peg$currPos) === 38) {
                  s4 = peg$c91;
                  peg$currPos++;
                } else {
                  s4 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c92);
                  }
                }
                peg$silentFails--;
                if (s4 === peg$FAILED) {
                  s3 = void 0;
                } else {
                  peg$currPos = s3;
                  s3 = peg$FAILED;
                }
                if (s3 !== peg$FAILED) {
                  s4 = peg$parsechar();
                  if (s4 !== peg$FAILED) {
                    s3 = [s3, s4];
                    s2 = s3;
                  } else {
                    peg$currPos = s2;
                    s2 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s2;
                  s2 = peg$FAILED;
                }
              }
            } else {
              s1 = peg$FAILED;
            }
            if (s1 !== peg$FAILED) {
              peg$savedPos = s0;
              s1 = peg$c477(s1);
            }
            s0 = s1;
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsecomment() {
            var s0, s1, s2, s3, s4, s5;
            var key = peg$currPos * 151 + 127, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parseopCommentOpen();
            if (s1 !== peg$FAILED) {
              s2 = [];
              s3 = peg$currPos;
              if (input.charCodeAt(peg$currPos) === 92) {
                s4 = peg$c478;
                peg$currPos++;
              } else {
                s4 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c479);
                }
              }
              if (s4 !== peg$FAILED) {
                s5 = peg$parseopCommentClose();
                if (s5 !== peg$FAILED) {
                  s4 = [s4, s5];
                  s3 = s4;
                } else {
                  peg$currPos = s3;
                  s3 = peg$FAILED;
                }
              } else {
                peg$currPos = s3;
                s3 = peg$FAILED;
              }
              if (s3 === peg$FAILED) {
                s3 = peg$currPos;
                s4 = peg$currPos;
                peg$silentFails++;
                s5 = peg$parseopCommentClose();
                peg$silentFails--;
                if (s5 === peg$FAILED) {
                  s4 = void 0;
                } else {
                  peg$currPos = s4;
                  s4 = peg$FAILED;
                }
                if (s4 !== peg$FAILED) {
                  s5 = peg$parsechar();
                  if (s5 !== peg$FAILED) {
                    s4 = [s4, s5];
                    s3 = s4;
                  } else {
                    peg$currPos = s3;
                    s3 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s3;
                  s3 = peg$FAILED;
                }
              }
              while (s3 !== peg$FAILED) {
                s2.push(s3);
                s3 = peg$currPos;
                if (input.charCodeAt(peg$currPos) === 92) {
                  s4 = peg$c478;
                  peg$currPos++;
                } else {
                  s4 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c479);
                  }
                }
                if (s4 !== peg$FAILED) {
                  s5 = peg$parseopCommentClose();
                  if (s5 !== peg$FAILED) {
                    s4 = [s4, s5];
                    s3 = s4;
                  } else {
                    peg$currPos = s3;
                    s3 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s3;
                  s3 = peg$FAILED;
                }
                if (s3 === peg$FAILED) {
                  s3 = peg$currPos;
                  s4 = peg$currPos;
                  peg$silentFails++;
                  s5 = peg$parseopCommentClose();
                  peg$silentFails--;
                  if (s5 === peg$FAILED) {
                    s4 = void 0;
                  } else {
                    peg$currPos = s4;
                    s4 = peg$FAILED;
                  }
                  if (s4 !== peg$FAILED) {
                    s5 = peg$parsechar();
                    if (s5 !== peg$FAILED) {
                      s4 = [s4, s5];
                      s3 = s4;
                    } else {
                      peg$currPos = s3;
                      s3 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s3;
                    s3 = peg$FAILED;
                  }
                }
              }
              if (s2 !== peg$FAILED) {
                s3 = peg$parseopCommentClose();
                if (s3 !== peg$FAILED) {
                  peg$savedPos = s0;
                  s1 = peg$c480(s2);
                  s0 = s1;
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsett() {
            var s0, s1, s2, s3, s4, s5, s6;
            var key = peg$currPos * 151 + 128, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parseopTt();
            if (s1 !== peg$FAILED) {
              if (input.charCodeAt(peg$currPos) === 40) {
                s2 = peg$c281;
                peg$currPos++;
              } else {
                s2 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c282);
                }
              }
              if (s2 !== peg$FAILED) {
                s3 = [];
                if (input.substr(peg$currPos, 2) === peg$c481) {
                  s4 = peg$c481;
                  peg$currPos += 2;
                } else {
                  s4 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c482);
                  }
                }
                if (s4 === peg$FAILED) {
                  s4 = peg$currPos;
                  s5 = peg$currPos;
                  peg$silentFails++;
                  if (input.charCodeAt(peg$currPos) === 41) {
                    s6 = peg$c272;
                    peg$currPos++;
                  } else {
                    s6 = peg$FAILED;
                    if (peg$silentFails === 0) {
                      peg$fail(peg$c273);
                    }
                  }
                  peg$silentFails--;
                  if (s6 === peg$FAILED) {
                    s5 = void 0;
                  } else {
                    peg$currPos = s5;
                    s5 = peg$FAILED;
                  }
                  if (s5 !== peg$FAILED) {
                    s6 = peg$parsechar();
                    if (s6 !== peg$FAILED) {
                      s5 = [s5, s6];
                      s4 = s5;
                    } else {
                      peg$currPos = s4;
                      s4 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s4;
                    s4 = peg$FAILED;
                  }
                }
                while (s4 !== peg$FAILED) {
                  s3.push(s4);
                  if (input.substr(peg$currPos, 2) === peg$c481) {
                    s4 = peg$c481;
                    peg$currPos += 2;
                  } else {
                    s4 = peg$FAILED;
                    if (peg$silentFails === 0) {
                      peg$fail(peg$c482);
                    }
                  }
                  if (s4 === peg$FAILED) {
                    s4 = peg$currPos;
                    s5 = peg$currPos;
                    peg$silentFails++;
                    if (input.charCodeAt(peg$currPos) === 41) {
                      s6 = peg$c272;
                      peg$currPos++;
                    } else {
                      s6 = peg$FAILED;
                      if (peg$silentFails === 0) {
                        peg$fail(peg$c273);
                      }
                    }
                    peg$silentFails--;
                    if (s6 === peg$FAILED) {
                      s5 = void 0;
                    } else {
                      peg$currPos = s5;
                      s5 = peg$FAILED;
                    }
                    if (s5 !== peg$FAILED) {
                      s6 = peg$parsechar();
                      if (s6 !== peg$FAILED) {
                        s5 = [s5, s6];
                        s4 = s5;
                      } else {
                        peg$currPos = s4;
                        s4 = peg$FAILED;
                      }
                    } else {
                      peg$currPos = s4;
                      s4 = peg$FAILED;
                    }
                  }
                }
                if (s3 !== peg$FAILED) {
                  if (input.charCodeAt(peg$currPos) === 41) {
                    s4 = peg$c272;
                    peg$currPos++;
                  } else {
                    s4 = peg$FAILED;
                    if (peg$silentFails === 0) {
                      peg$fail(peg$c273);
                    }
                  }
                  if (s4 !== peg$FAILED) {
                    peg$savedPos = s0;
                    s1 = peg$c483(s3);
                    s0 = s1;
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseprimed() {
            var s0, s1, s2, s3;
            var key = peg$currPos * 151 + 129, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parseprimedbase();
            if (s1 !== peg$FAILED) {
              s2 = [];
              s3 = peg$parseprime();
              if (s3 !== peg$FAILED) {
                while (s3 !== peg$FAILED) {
                  s2.push(s3);
                  s3 = peg$parseprime();
                }
              } else {
                s2 = peg$FAILED;
              }
              if (s2 !== peg$FAILED) {
                peg$savedPos = s0;
                s1 = peg$c484(s1, s2);
                s0 = s1;
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseprimedbase() {
            var s0, s1;
            var key = peg$currPos * 151 + 130, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$parseentity();
            if (s0 === peg$FAILED) {
              s0 = peg$parsebasicOperator();
              if (s0 === peg$FAILED) {
                s0 = peg$currPos;
                s1 = peg$parseopNary();
                if (s1 !== peg$FAILED) {
                  peg$savedPos = s0;
                  s1 = peg$c485(s1);
                }
                s0 = s1;
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseprime() {
            var s0, s1;
            var key = peg$currPos * 151 + 131, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            if (input.charCodeAt(peg$currPos) === 39) {
              s1 = peg$c357;
              peg$currPos++;
            } else {
              s1 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c358);
              }
            }
            if (s1 === peg$FAILED) {
              if (input.charCodeAt(peg$currPos) === 8242) {
                s1 = peg$c359;
                peg$currPos++;
              } else {
                s1 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c360);
                }
              }
            }
            if (s1 !== peg$FAILED) {
              peg$savedPos = s0;
              s1 = peg$c486();
            }
            s0 = s1;
            if (s0 === peg$FAILED) {
              s0 = peg$currPos;
              if (input.charCodeAt(peg$currPos) === 8243) {
                s1 = peg$c361;
                peg$currPos++;
              } else {
                s1 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c362);
                }
              }
              if (s1 !== peg$FAILED) {
                peg$savedPos = s0;
                s1 = peg$c487();
              }
              s0 = s1;
              if (s0 === peg$FAILED) {
                s0 = peg$currPos;
                if (input.charCodeAt(peg$currPos) === 8244) {
                  s1 = peg$c363;
                  peg$currPos++;
                } else {
                  s1 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c364);
                  }
                }
                if (s1 !== peg$FAILED) {
                  peg$savedPos = s0;
                  s1 = peg$c488();
                }
                s0 = s1;
                if (s0 === peg$FAILED) {
                  s0 = peg$currPos;
                  if (input.charCodeAt(peg$currPos) === 8279) {
                    s1 = peg$c365;
                    peg$currPos++;
                  } else {
                    s1 = peg$FAILED;
                    if (peg$silentFails === 0) {
                      peg$fail(peg$c366);
                    }
                  }
                  if (s1 !== peg$FAILED) {
                    peg$savedPos = s0;
                    s1 = peg$c489();
                  }
                  s0 = s1;
                }
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsefactorial() {
            var s0, s1, s2;
            var key = peg$currPos * 151 + 132, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parseentity();
            if (s1 !== peg$FAILED) {
              if (input.charCodeAt(peg$currPos) === 8252) {
                s2 = peg$c367;
                peg$currPos++;
              } else {
                s2 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c368);
                }
              }
              if (s2 === peg$FAILED) {
                if (input.substr(peg$currPos, 2) === peg$c259) {
                  s2 = peg$c259;
                  peg$currPos += 2;
                } else {
                  s2 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c260);
                  }
                }
              }
              if (s2 !== peg$FAILED) {
                peg$savedPos = s0;
                s1 = peg$c490(s1);
                s0 = s1;
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            if (s0 === peg$FAILED) {
              s0 = peg$currPos;
              s1 = peg$parseentity();
              if (s1 !== peg$FAILED) {
                if (input.charCodeAt(peg$currPos) === 33) {
                  s2 = peg$c369;
                  peg$currPos++;
                } else {
                  s2 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c370);
                  }
                }
                if (s2 !== peg$FAILED) {
                  peg$savedPos = s0;
                  s1 = peg$c491(s1);
                  s0 = s1;
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsearg() {
            var s0, s1, s2, s3, s4, s5;
            var key = peg$currPos * 151 + 133, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            if (input.charCodeAt(peg$currPos) === 9424) {
              s1 = peg$c492;
              peg$currPos++;
            } else {
              s1 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c493);
              }
            }
            if (s1 !== peg$FAILED) {
              s2 = [];
              s3 = peg$parse\u03B1ASCII();
              if (s3 !== peg$FAILED) {
                while (s3 !== peg$FAILED) {
                  s2.push(s3);
                  s3 = peg$parse\u03B1ASCII();
                }
              } else {
                s2 = peg$FAILED;
              }
              if (s2 !== peg$FAILED) {
                s3 = peg$parse__();
                if (s3 === peg$FAILED) {
                  s3 = null;
                }
                if (s3 !== peg$FAILED) {
                  s4 = peg$parseexp();
                  if (s4 !== peg$FAILED) {
                    peg$savedPos = s0;
                    s1 = peg$c494(s2, s4);
                    s0 = s1;
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            if (s0 === peg$FAILED) {
              s0 = peg$currPos;
              if (input.substr(peg$currPos, 2) === peg$c495) {
                s1 = peg$c495;
                peg$currPos += 2;
              } else {
                s1 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c496);
                }
              }
              if (s1 !== peg$FAILED) {
                s2 = [];
                s3 = peg$parse\u03B1ASCII();
                if (s3 !== peg$FAILED) {
                  while (s3 !== peg$FAILED) {
                    s2.push(s3);
                    s3 = peg$parse\u03B1ASCII();
                  }
                } else {
                  s2 = peg$FAILED;
                }
                if (s2 !== peg$FAILED) {
                  s3 = peg$parse__();
                  if (s3 === peg$FAILED) {
                    s3 = null;
                  }
                  if (s3 !== peg$FAILED) {
                    s4 = peg$parseexp();
                    if (s4 !== peg$FAILED) {
                      if (input.charCodeAt(peg$currPos) === 41) {
                        s5 = peg$c272;
                        peg$currPos++;
                      } else {
                        s5 = peg$FAILED;
                        if (peg$silentFails === 0) {
                          peg$fail(peg$c273);
                        }
                      }
                      if (s5 !== peg$FAILED) {
                        peg$savedPos = s0;
                        s1 = peg$c497(s2, s4);
                        s0 = s1;
                      } else {
                        peg$currPos = s0;
                        s0 = peg$FAILED;
                      }
                    } else {
                      peg$currPos = s0;
                      s0 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseentity() {
            var s0, s1, s2, s3;
            var key = peg$currPos * 151 + 134, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parseexpBracket();
            if (s1 !== peg$FAILED) {
              s2 = peg$currPos;
              peg$silentFails++;
              if (input.charCodeAt(peg$currPos) === 160) {
                s3 = peg$c498;
                peg$currPos++;
              } else {
                s3 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c499);
                }
              }
              if (s3 === peg$FAILED) {
                s3 = peg$parsediacritic();
              }
              peg$silentFails--;
              if (s3 === peg$FAILED) {
                s2 = void 0;
              } else {
                peg$currPos = s2;
                s2 = peg$FAILED;
              }
              if (s2 !== peg$FAILED) {
                peg$savedPos = s0;
                s1 = peg$c328(s1);
                s0 = s1;
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            if (s0 === peg$FAILED) {
              s0 = peg$parseabsoluteValue();
              if (s0 === peg$FAILED) {
                s0 = peg$parseatoms();
                if (s0 === peg$FAILED) {
                  s0 = peg$parsearg();
                  if (s0 === peg$FAILED) {
                    s0 = peg$parsenumber();
                    if (s0 === peg$FAILED) {
                      s0 = peg$parsearg();
                      if (s0 === peg$FAILED) {
                        s0 = peg$currPos;
                        if (input.charCodeAt(peg$currPos) === 92) {
                          s1 = peg$c478;
                          peg$currPos++;
                        } else {
                          s1 = peg$FAILED;
                          if (peg$silentFails === 0) {
                            peg$fail(peg$c479);
                          }
                        }
                        if (s1 !== peg$FAILED) {
                          s2 = peg$parsechar();
                          if (s2 !== peg$FAILED) {
                            peg$savedPos = s0;
                            s1 = peg$c500(s2);
                            s0 = s1;
                          } else {
                            peg$currPos = s0;
                            s0 = peg$FAILED;
                          }
                        } else {
                          peg$currPos = s0;
                          s0 = peg$FAILED;
                        }
                      }
                    }
                  }
                }
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseatoms() {
            var s0, s1, s2;
            var key = peg$currPos * 151 + 135, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = [];
            s2 = peg$parseatom();
            if (s2 !== peg$FAILED) {
              while (s2 !== peg$FAILED) {
                s1.push(s2);
                s2 = peg$parseatom();
              }
            } else {
              s1 = peg$FAILED;
            }
            if (s1 !== peg$FAILED) {
              peg$savedPos = s0;
              s1 = peg$c501(s1);
            }
            s0 = s1;
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseatom() {
            var s0, s1;
            var key = peg$currPos * 151 + 136, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$parsediacriticized();
            if (s0 === peg$FAILED) {
              s0 = peg$currPos;
              s1 = peg$parse\u03B1n();
              if (s1 !== peg$FAILED) {
                peg$savedPos = s0;
                s1 = peg$c502(s1);
              }
              s0 = s1;
              if (s0 === peg$FAILED) {
                s0 = peg$parsemathspaces();
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsediacriticized() {
            var s0, s1, s2;
            var key = peg$currPos * 151 + 137, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parsediacriticbase();
            if (s1 !== peg$FAILED) {
              s2 = peg$parsediacritics();
              if (s2 !== peg$FAILED) {
                peg$savedPos = s0;
                s1 = peg$c503(s1, s2);
                s0 = s1;
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsediacriticbase() {
            var s0, s1, s2, s3, s4;
            var key = peg$currPos * 151 + 138, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parse\u03B1n();
            if (s1 !== peg$FAILED) {
              peg$savedPos = s0;
              s1 = peg$c504(s1);
            }
            s0 = s1;
            if (s0 === peg$FAILED) {
              s0 = peg$currPos;
              s1 = peg$parsenn();
              if (s1 !== peg$FAILED) {
                peg$savedPos = s0;
                s1 = peg$c505(s1);
              }
              s0 = s1;
              if (s0 === peg$FAILED) {
                s0 = peg$currPos;
                if (input.charCodeAt(peg$currPos) === 40) {
                  s1 = peg$c281;
                  peg$currPos++;
                } else {
                  s1 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c282);
                  }
                }
                if (s1 !== peg$FAILED) {
                  s2 = peg$parseexp();
                  if (s2 !== peg$FAILED) {
                    if (input.charCodeAt(peg$currPos) === 41) {
                      s3 = peg$c272;
                      peg$currPos++;
                    } else {
                      s3 = peg$FAILED;
                      if (peg$silentFails === 0) {
                        peg$fail(peg$c273);
                      }
                    }
                    if (s3 !== peg$FAILED) {
                      if (input.charCodeAt(peg$currPos) === 160) {
                        s4 = peg$c498;
                        peg$currPos++;
                      } else {
                        s4 = peg$FAILED;
                        if (peg$silentFails === 0) {
                          peg$fail(peg$c499);
                        }
                      }
                      if (s4 === peg$FAILED) {
                        s4 = null;
                      }
                      if (s4 !== peg$FAILED) {
                        peg$savedPos = s0;
                        s1 = peg$c506(s2);
                        s0 = s1;
                      } else {
                        peg$currPos = s0;
                        s0 = peg$FAILED;
                      }
                    } else {
                      peg$currPos = s0;
                      s0 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsediacritics() {
            var s0, s1, s2;
            var key = peg$currPos * 151 + 139, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = [];
            s2 = peg$parsediacritic();
            if (s2 !== peg$FAILED) {
              while (s2 !== peg$FAILED) {
                s1.push(s2);
                s2 = peg$parsediacritic();
              }
            } else {
              s1 = peg$FAILED;
            }
            if (s1 !== peg$FAILED) {
              peg$savedPos = s0;
              s1 = peg$c507(s1);
            }
            s0 = s1;
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsemathspaces() {
            var s0, s1, s2;
            var key = peg$currPos * 151 + 140, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = [];
            s2 = peg$parsemathspace();
            if (s2 !== peg$FAILED) {
              while (s2 !== peg$FAILED) {
                s1.push(s2);
                s2 = peg$parsemathspace();
              }
            } else {
              s1 = peg$FAILED;
            }
            if (s1 !== peg$FAILED) {
              peg$savedPos = s0;
              s1 = peg$c508(s1);
            }
            s0 = s1;
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsemathspace() {
            var s0, s1, s2;
            var key = peg$currPos * 151 + 141, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            if (input.charCodeAt(peg$currPos) === 8203) {
              s1 = peg$c509;
              peg$currPos++;
            } else {
              s1 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c510);
              }
            }
            if (s1 !== peg$FAILED) {
              peg$savedPos = s0;
              s1 = peg$c511();
            }
            s0 = s1;
            if (s0 === peg$FAILED) {
              s0 = peg$currPos;
              if (input.charCodeAt(peg$currPos) === 8202) {
                s1 = peg$c512;
                peg$currPos++;
              } else {
                s1 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c513);
                }
              }
              if (s1 !== peg$FAILED) {
                peg$savedPos = s0;
                s1 = peg$c514();
              }
              s0 = s1;
              if (s0 === peg$FAILED) {
                s0 = peg$currPos;
                if (input.charCodeAt(peg$currPos) === 8202) {
                  s1 = peg$c512;
                  peg$currPos++;
                } else {
                  s1 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c513);
                  }
                }
                if (s1 !== peg$FAILED) {
                  if (input.charCodeAt(peg$currPos) === 8202) {
                    s2 = peg$c512;
                    peg$currPos++;
                  } else {
                    s2 = peg$FAILED;
                    if (peg$silentFails === 0) {
                      peg$fail(peg$c513);
                    }
                  }
                  if (s2 !== peg$FAILED) {
                    peg$savedPos = s0;
                    s1 = peg$c515();
                    s0 = s1;
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
                if (s0 === peg$FAILED) {
                  s0 = peg$currPos;
                  if (input.charCodeAt(peg$currPos) === 8201) {
                    s1 = peg$c516;
                    peg$currPos++;
                  } else {
                    s1 = peg$FAILED;
                    if (peg$silentFails === 0) {
                      peg$fail(peg$c517);
                    }
                  }
                  if (s1 !== peg$FAILED) {
                    peg$savedPos = s0;
                    s1 = peg$c518();
                  }
                  s0 = s1;
                  if (s0 === peg$FAILED) {
                    s0 = peg$currPos;
                    if (input.charCodeAt(peg$currPos) === 8287) {
                      s1 = peg$c519;
                      peg$currPos++;
                    } else {
                      s1 = peg$FAILED;
                      if (peg$silentFails === 0) {
                        peg$fail(peg$c520);
                      }
                    }
                    if (s1 !== peg$FAILED) {
                      peg$savedPos = s0;
                      s1 = peg$c521();
                    }
                    s0 = s1;
                    if (s0 === peg$FAILED) {
                      s0 = peg$currPos;
                      if (input.charCodeAt(peg$currPos) === 8197) {
                        s1 = peg$c522;
                        peg$currPos++;
                      } else {
                        s1 = peg$FAILED;
                        if (peg$silentFails === 0) {
                          peg$fail(peg$c523);
                        }
                      }
                      if (s1 !== peg$FAILED) {
                        peg$savedPos = s0;
                        s1 = peg$c524();
                      }
                      s0 = s1;
                      if (s0 === peg$FAILED) {
                        s0 = peg$currPos;
                        if (input.charCodeAt(peg$currPos) === 8196) {
                          s1 = peg$c525;
                          peg$currPos++;
                        } else {
                          s1 = peg$FAILED;
                          if (peg$silentFails === 0) {
                            peg$fail(peg$c526);
                          }
                        }
                        if (s1 !== peg$FAILED) {
                          peg$savedPos = s0;
                          s1 = peg$c527();
                        }
                        s0 = s1;
                        if (s0 === peg$FAILED) {
                          s0 = peg$currPos;
                          if (input.charCodeAt(peg$currPos) === 8196) {
                            s1 = peg$c525;
                            peg$currPos++;
                          } else {
                            s1 = peg$FAILED;
                            if (peg$silentFails === 0) {
                              peg$fail(peg$c526);
                            }
                          }
                          if (s1 !== peg$FAILED) {
                            if (input.charCodeAt(peg$currPos) === 8202) {
                              s2 = peg$c512;
                              peg$currPos++;
                            } else {
                              s2 = peg$FAILED;
                              if (peg$silentFails === 0) {
                                peg$fail(peg$c513);
                              }
                            }
                            if (s2 !== peg$FAILED) {
                              peg$savedPos = s0;
                              s1 = peg$c528();
                              s0 = s1;
                            } else {
                              peg$currPos = s0;
                              s0 = peg$FAILED;
                            }
                          } else {
                            peg$currPos = s0;
                            s0 = peg$FAILED;
                          }
                          if (s0 === peg$FAILED) {
                            s0 = peg$currPos;
                            if (input.charCodeAt(peg$currPos) === 8194) {
                              s1 = peg$c529;
                              peg$currPos++;
                            } else {
                              s1 = peg$FAILED;
                              if (peg$silentFails === 0) {
                                peg$fail(peg$c530);
                              }
                            }
                            if (s1 !== peg$FAILED) {
                              peg$savedPos = s0;
                              s1 = peg$c531();
                            }
                            s0 = s1;
                            if (s0 === peg$FAILED) {
                              s0 = peg$currPos;
                              if (input.charCodeAt(peg$currPos) === 8195) {
                                s1 = peg$c532;
                                peg$currPos++;
                              } else {
                                s1 = peg$FAILED;
                                if (peg$silentFails === 0) {
                                  peg$fail(peg$c533);
                                }
                              }
                              if (s1 !== peg$FAILED) {
                                peg$savedPos = s0;
                                s1 = peg$c534();
                              }
                              s0 = s1;
                              if (s0 === peg$FAILED) {
                                s0 = peg$currPos;
                                if (input.charCodeAt(peg$currPos) === 160) {
                                  s1 = peg$c498;
                                  peg$currPos++;
                                } else {
                                  s1 = peg$FAILED;
                                  if (peg$silentFails === 0) {
                                    peg$fail(peg$c499);
                                  }
                                }
                                if (s1 !== peg$FAILED) {
                                  peg$savedPos = s0;
                                  s1 = peg$c535();
                                }
                                s0 = s1;
                              }
                            }
                          }
                        }
                      }
                    }
                  }
                }
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsenumber() {
            var s0, s1, s2, s3;
            var key = peg$currPos * 151 + 142, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parseopDecimal();
            if (s1 !== peg$FAILED) {
              s2 = peg$parsedigits();
              if (s2 !== peg$FAILED) {
                peg$savedPos = s0;
                s1 = peg$c536(s1, s2);
                s0 = s1;
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            if (s0 === peg$FAILED) {
              s0 = peg$currPos;
              s1 = peg$parsedigits();
              if (s1 !== peg$FAILED) {
                s2 = peg$parseopDecimal();
                if (s2 !== peg$FAILED) {
                  s3 = peg$parsedigits();
                  if (s3 !== peg$FAILED) {
                    peg$savedPos = s0;
                    s1 = peg$c537(s1, s2, s3);
                    s0 = s1;
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
              if (s0 === peg$FAILED) {
                s0 = peg$currPos;
                s1 = peg$parsedigits();
                if (s1 !== peg$FAILED) {
                  peg$savedPos = s0;
                  s1 = peg$c538(s1);
                }
                s0 = s1;
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parsedigits() {
            var s0, s1, s2;
            var key = peg$currPos * 151 + 143, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = [];
            s2 = peg$parsenn();
            if (s2 !== peg$FAILED) {
              while (s2 !== peg$FAILED) {
                s1.push(s2);
                s2 = peg$parsenn();
              }
            } else {
              s1 = peg$FAILED;
            }
            if (s1 !== peg$FAILED) {
              peg$savedPos = s0;
              s1 = peg$c539(s1);
            }
            s0 = s1;
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseinterval() {
            var s0, s1, s2, s3;
            var key = peg$currPos * 151 + 144, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parse\u03B1nOrNumber();
            if (s1 !== peg$FAILED) {
              if (input.charCodeAt(peg$currPos) === 44) {
                s2 = peg$c103;
                peg$currPos++;
              } else {
                s2 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c104);
                }
              }
              if (s2 !== peg$FAILED) {
                s3 = peg$parse\u03B1nOrNumber();
                if (s3 !== peg$FAILED) {
                  s1 = [s1, s2, s3];
                  s0 = s1;
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseexpBracket() {
            var s0, s1, s2, s3, s4, s5;
            var key = peg$currPos * 151 + 145, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            if (input.substr(peg$currPos, 2) === peg$c540) {
              s1 = peg$c540;
              peg$currPos += 2;
            } else {
              s1 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c541);
              }
            }
            if (s1 === peg$FAILED) {
              if (input.charCodeAt(peg$currPos) === 8214) {
                s1 = peg$c542;
                peg$currPos++;
              } else {
                s1 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c543);
                }
              }
            }
            if (s1 !== peg$FAILED) {
              s2 = peg$parseexp();
              if (s2 !== peg$FAILED) {
                if (input.substr(peg$currPos, 2) === peg$c540) {
                  s3 = peg$c540;
                  peg$currPos += 2;
                } else {
                  s3 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c541);
                  }
                }
                if (s3 === peg$FAILED) {
                  if (input.charCodeAt(peg$currPos) === 8214) {
                    s3 = peg$c542;
                    peg$currPos++;
                  } else {
                    s3 = peg$FAILED;
                    if (peg$silentFails === 0) {
                      peg$fail(peg$c543);
                    }
                  }
                }
                if (s3 !== peg$FAILED) {
                  peg$savedPos = s0;
                  s1 = peg$c544(s2);
                  s0 = s1;
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            if (s0 === peg$FAILED) {
              s0 = peg$currPos;
              if (input.charCodeAt(peg$currPos) === 124) {
                s1 = peg$c351;
                peg$currPos++;
              } else {
                s1 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c352);
                }
              }
              if (s1 !== peg$FAILED) {
                s2 = peg$parseexp();
                if (s2 !== peg$FAILED) {
                  if (input.charCodeAt(peg$currPos) === 124) {
                    s3 = peg$c351;
                    peg$currPos++;
                  } else {
                    s3 = peg$FAILED;
                    if (peg$silentFails === 0) {
                      peg$fail(peg$c352);
                    }
                  }
                  if (s3 !== peg$FAILED) {
                    peg$savedPos = s0;
                    s1 = peg$c545(s2);
                    s0 = s1;
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
              if (s0 === peg$FAILED) {
                s0 = peg$currPos;
                if (input.charCodeAt(peg$currPos) === 124) {
                  s1 = peg$c351;
                  peg$currPos++;
                } else {
                  s1 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c352);
                  }
                }
                if (s1 !== peg$FAILED) {
                  s2 = peg$parseexp();
                  if (s2 !== peg$FAILED) {
                    s3 = peg$currPos;
                    peg$silentFails++;
                    if (input.charCodeAt(peg$currPos) === 41) {
                      s4 = peg$c272;
                      peg$currPos++;
                    } else {
                      s4 = peg$FAILED;
                      if (peg$silentFails === 0) {
                        peg$fail(peg$c273);
                      }
                    }
                    peg$silentFails--;
                    if (s4 === peg$FAILED) {
                      s3 = void 0;
                    } else {
                      peg$currPos = s3;
                      s3 = peg$FAILED;
                    }
                    if (s3 !== peg$FAILED) {
                      s4 = peg$parseexpBracketClose();
                      if (s4 !== peg$FAILED) {
                        peg$savedPos = s0;
                        s1 = peg$c546(s2, s4);
                        s0 = s1;
                      } else {
                        peg$currPos = s0;
                        s0 = peg$FAILED;
                      }
                    } else {
                      peg$currPos = s0;
                      s0 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
                if (s0 === peg$FAILED) {
                  s0 = peg$currPos;
                  if (input.charCodeAt(peg$currPos) === 40) {
                    s1 = peg$c281;
                    peg$currPos++;
                  } else {
                    s1 = peg$FAILED;
                    if (peg$silentFails === 0) {
                      peg$fail(peg$c282);
                    }
                  }
                  if (s1 !== peg$FAILED) {
                    s2 = peg$parseinterval();
                    if (s2 !== peg$FAILED) {
                      if (input.charCodeAt(peg$currPos) === 93) {
                        s3 = peg$c99;
                        peg$currPos++;
                      } else {
                        s3 = peg$FAILED;
                        if (peg$silentFails === 0) {
                          peg$fail(peg$c100);
                        }
                      }
                      if (s3 !== peg$FAILED) {
                        peg$savedPos = s0;
                        s1 = peg$c547(s2);
                        s0 = s1;
                      } else {
                        peg$currPos = s0;
                        s0 = peg$FAILED;
                      }
                    } else {
                      peg$currPos = s0;
                      s0 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                  if (s0 === peg$FAILED) {
                    s0 = peg$currPos;
                    if (input.charCodeAt(peg$currPos) === 91) {
                      s1 = peg$c548;
                      peg$currPos++;
                    } else {
                      s1 = peg$FAILED;
                      if (peg$silentFails === 0) {
                        peg$fail(peg$c549);
                      }
                    }
                    if (s1 !== peg$FAILED) {
                      s2 = peg$parseinterval();
                      if (s2 !== peg$FAILED) {
                        if (input.charCodeAt(peg$currPos) === 41) {
                          s3 = peg$c272;
                          peg$currPos++;
                        } else {
                          s3 = peg$FAILED;
                          if (peg$silentFails === 0) {
                            peg$fail(peg$c273);
                          }
                        }
                        if (s3 !== peg$FAILED) {
                          peg$savedPos = s0;
                          s1 = peg$c550(s2);
                          s0 = s1;
                        } else {
                          peg$currPos = s0;
                          s0 = peg$FAILED;
                        }
                      } else {
                        peg$currPos = s0;
                        s0 = peg$FAILED;
                      }
                    } else {
                      peg$currPos = s0;
                      s0 = peg$FAILED;
                    }
                    if (s0 === peg$FAILED) {
                      s0 = peg$currPos;
                      s1 = peg$parseopSquareBrackets();
                      if (s1 !== peg$FAILED) {
                        s2 = peg$parseinterval();
                        if (s2 !== peg$FAILED) {
                          s3 = peg$parseopSquareBrackets();
                          if (s3 !== peg$FAILED) {
                            peg$savedPos = s0;
                            s1 = peg$c551(s1, s2, s3);
                            s0 = s1;
                          } else {
                            peg$currPos = s0;
                            s0 = peg$FAILED;
                          }
                        } else {
                          peg$currPos = s0;
                          s0 = peg$FAILED;
                        }
                      } else {
                        peg$currPos = s0;
                        s0 = peg$FAILED;
                      }
                      if (s0 === peg$FAILED) {
                        s0 = peg$currPos;
                        if (input.charCodeAt(peg$currPos) === 40) {
                          s1 = peg$c281;
                          peg$currPos++;
                        } else {
                          s1 = peg$FAILED;
                          if (peg$silentFails === 0) {
                            peg$fail(peg$c282);
                          }
                        }
                        if (s1 !== peg$FAILED) {
                          s2 = peg$parseexp();
                          if (s2 !== peg$FAILED) {
                            if (input.charCodeAt(peg$currPos) === 124) {
                              s3 = peg$c351;
                              peg$currPos++;
                            } else {
                              s3 = peg$FAILED;
                              if (peg$silentFails === 0) {
                                peg$fail(peg$c352);
                              }
                            }
                            if (s3 !== peg$FAILED) {
                              s4 = peg$parseexp();
                              if (s4 !== peg$FAILED) {
                                if (input.charCodeAt(peg$currPos) === 41) {
                                  s5 = peg$c272;
                                  peg$currPos++;
                                } else {
                                  s5 = peg$FAILED;
                                  if (peg$silentFails === 0) {
                                    peg$fail(peg$c273);
                                  }
                                }
                                if (s5 !== peg$FAILED) {
                                  peg$savedPos = s0;
                                  s1 = peg$c552(s2, s4);
                                  s0 = s1;
                                } else {
                                  peg$currPos = s0;
                                  s0 = peg$FAILED;
                                }
                              } else {
                                peg$currPos = s0;
                                s0 = peg$FAILED;
                              }
                            } else {
                              peg$currPos = s0;
                              s0 = peg$FAILED;
                            }
                          } else {
                            peg$currPos = s0;
                            s0 = peg$FAILED;
                          }
                        } else {
                          peg$currPos = s0;
                          s0 = peg$FAILED;
                        }
                        if (s0 === peg$FAILED) {
                          s0 = peg$currPos;
                          s1 = peg$parseexpBracketOpen();
                          if (s1 !== peg$FAILED) {
                            s2 = peg$parse__();
                            if (s2 === peg$FAILED) {
                              s2 = null;
                            }
                            if (s2 !== peg$FAILED) {
                              s3 = peg$parseexpBracketClose();
                              if (s3 !== peg$FAILED) {
                                peg$savedPos = s0;
                                s1 = peg$c553(s1, s3);
                                s0 = s1;
                              } else {
                                peg$currPos = s0;
                                s0 = peg$FAILED;
                              }
                            } else {
                              peg$currPos = s0;
                              s0 = peg$FAILED;
                            }
                          } else {
                            peg$currPos = s0;
                            s0 = peg$FAILED;
                          }
                          if (s0 === peg$FAILED) {
                            s0 = peg$currPos;
                            s1 = peg$parseexpBracketOpen();
                            if (s1 !== peg$FAILED) {
                              s2 = peg$parseexpBracketContents();
                              if (s2 !== peg$FAILED) {
                                s3 = peg$parseexpBracketClose();
                                if (s3 !== peg$FAILED) {
                                  peg$savedPos = s0;
                                  s1 = peg$c554(s1, s2, s3);
                                  s0 = s1;
                                } else {
                                  peg$currPos = s0;
                                  s0 = peg$FAILED;
                                }
                              } else {
                                peg$currPos = s0;
                                s0 = peg$FAILED;
                              }
                            } else {
                              peg$currPos = s0;
                              s0 = peg$FAILED;
                            }
                            if (s0 === peg$FAILED) {
                              s0 = peg$currPos;
                              if (input.substr(peg$currPos, 2) === peg$c555) {
                                s1 = peg$c555;
                                peg$currPos += 2;
                              } else {
                                s1 = peg$FAILED;
                                if (peg$silentFails === 0) {
                                  peg$fail(peg$c556);
                                }
                              }
                              if (s1 !== peg$FAILED) {
                                s2 = peg$parsearows();
                                if (s2 !== peg$FAILED) {
                                  if (input.charCodeAt(peg$currPos) === 41) {
                                    s3 = peg$c272;
                                    peg$currPos++;
                                  } else {
                                    s3 = peg$FAILED;
                                    if (peg$silentFails === 0) {
                                      peg$fail(peg$c273);
                                    }
                                  }
                                  if (s3 !== peg$FAILED) {
                                    peg$savedPos = s0;
                                    s1 = peg$c557(s2);
                                    s0 = s1;
                                  } else {
                                    peg$currPos = s0;
                                    s0 = peg$FAILED;
                                  }
                                } else {
                                  peg$currPos = s0;
                                  s0 = peg$FAILED;
                                }
                              } else {
                                peg$currPos = s0;
                                s0 = peg$FAILED;
                              }
                              if (s0 === peg$FAILED) {
                                s0 = peg$currPos;
                                if (input.substr(peg$currPos, 2) === peg$c558) {
                                  s1 = peg$c558;
                                  peg$currPos += 2;
                                } else {
                                  s1 = peg$FAILED;
                                  if (peg$silentFails === 0) {
                                    peg$fail(peg$c559);
                                  }
                                }
                                if (s1 !== peg$FAILED) {
                                  s2 = peg$parsearows();
                                  if (s2 !== peg$FAILED) {
                                    if (input.charCodeAt(peg$currPos) === 12311) {
                                      s3 = peg$c383;
                                      peg$currPos++;
                                    } else {
                                      s3 = peg$FAILED;
                                      if (peg$silentFails === 0) {
                                        peg$fail(peg$c384);
                                      }
                                    }
                                    if (s3 !== peg$FAILED) {
                                      peg$savedPos = s0;
                                      s1 = peg$c557(s2);
                                      s0 = s1;
                                    } else {
                                      peg$currPos = s0;
                                      s0 = peg$FAILED;
                                    }
                                  } else {
                                    peg$currPos = s0;
                                    s0 = peg$FAILED;
                                  }
                                } else {
                                  peg$currPos = s0;
                                  s0 = peg$FAILED;
                                }
                                if (s0 === peg$FAILED) {
                                  s0 = peg$currPos;
                                  s1 = peg$parseexpBracketOpen();
                                  if (s1 !== peg$FAILED) {
                                    peg$savedPos = s0;
                                    s1 = peg$c560(s1);
                                  }
                                  s0 = s1;
                                }
                              }
                            }
                          }
                        }
                      }
                    }
                  }
                }
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseopSquareBrackets() {
            var s0;
            var key = peg$currPos * 151 + 146, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            if (input.charCodeAt(peg$currPos) === 93) {
              s0 = peg$c99;
              peg$currPos++;
            } else {
              s0 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c100);
              }
            }
            if (s0 === peg$FAILED) {
              if (input.charCodeAt(peg$currPos) === 91) {
                s0 = peg$c548;
                peg$currPos++;
              } else {
                s0 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c549);
                }
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseexpBracketOpen() {
            var s0, s1, s2, s3;
            var key = peg$currPos * 151 + 147, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            if (input.charCodeAt(peg$currPos) === 12310) {
              s1 = peg$c561;
              peg$currPos++;
            } else {
              s1 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c562);
              }
            }
            if (s1 !== peg$FAILED) {
              peg$savedPos = s0;
              s1 = peg$c563();
            }
            s0 = s1;
            if (s0 === peg$FAILED) {
              s0 = peg$currPos;
              s1 = peg$parseopOpen();
              if (s1 !== peg$FAILED) {
                peg$savedPos = s0;
                s1 = peg$c564(s1);
              }
              s0 = s1;
              if (s0 === peg$FAILED) {
                s0 = peg$currPos;
                if (input.charCodeAt(peg$currPos) === 9500) {
                  s1 = peg$c565;
                  peg$currPos++;
                } else {
                  s1 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c566);
                  }
                }
                if (s1 !== peg$FAILED) {
                  s2 = peg$parsebitmask();
                  if (s2 !== peg$FAILED) {
                    s3 = peg$parseopOpen();
                    if (s3 === peg$FAILED) {
                      s3 = peg$parseopClose();
                    }
                    if (s3 !== peg$FAILED) {
                      peg$savedPos = s0;
                      s1 = peg$c567(s2, s3);
                      s0 = s1;
                    } else {
                      peg$currPos = s0;
                      s0 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
                if (s0 === peg$FAILED) {
                  s0 = peg$currPos;
                  if (input.charCodeAt(peg$currPos) === 9500) {
                    s1 = peg$c565;
                    peg$currPos++;
                  } else {
                    s1 = peg$FAILED;
                    if (peg$silentFails === 0) {
                      peg$fail(peg$c566);
                    }
                  }
                  if (s1 !== peg$FAILED) {
                    s2 = peg$parseopOpen();
                    if (s2 === peg$FAILED) {
                      s2 = peg$parseopClose();
                      if (s2 === peg$FAILED) {
                        if (input.charCodeAt(peg$currPos) === 124) {
                          s2 = peg$c351;
                          peg$currPos++;
                        } else {
                          s2 = peg$FAILED;
                          if (peg$silentFails === 0) {
                            peg$fail(peg$c352);
                          }
                        }
                        if (s2 === peg$FAILED) {
                          if (input.charCodeAt(peg$currPos) === 8214) {
                            s2 = peg$c542;
                            peg$currPos++;
                          } else {
                            s2 = peg$FAILED;
                            if (peg$silentFails === 0) {
                              peg$fail(peg$c543);
                            }
                          }
                        }
                      }
                    }
                    if (s2 !== peg$FAILED) {
                      peg$savedPos = s0;
                      s1 = peg$c564(s2);
                      s0 = s1;
                    } else {
                      peg$currPos = s0;
                      s0 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                  if (s0 === peg$FAILED) {
                    s0 = peg$currPos;
                    if (input.charCodeAt(peg$currPos) === 9500) {
                      s1 = peg$c565;
                      peg$currPos++;
                    } else {
                      s1 = peg$FAILED;
                      if (peg$silentFails === 0) {
                        peg$fail(peg$c566);
                      }
                    }
                    if (s1 !== peg$FAILED) {
                      peg$savedPos = s0;
                      s1 = peg$c563();
                    }
                    s0 = s1;
                  }
                }
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseexpBracketClose() {
            var s0, s1, s2, s3;
            var key = peg$currPos * 151 + 148, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            if (input.charCodeAt(peg$currPos) === 12311) {
              s1 = peg$c383;
              peg$currPos++;
            } else {
              s1 = peg$FAILED;
              if (peg$silentFails === 0) {
                peg$fail(peg$c384);
              }
            }
            if (s1 !== peg$FAILED) {
              peg$savedPos = s0;
              s1 = peg$c563();
            }
            s0 = s1;
            if (s0 === peg$FAILED) {
              s0 = peg$currPos;
              s1 = peg$parseopClose();
              if (s1 !== peg$FAILED) {
                peg$savedPos = s0;
                s1 = peg$c568(s1);
              }
              s0 = s1;
              if (s0 === peg$FAILED) {
                s0 = peg$currPos;
                if (input.substr(peg$currPos, 2) === peg$c569) {
                  s1 = peg$c569;
                  peg$currPos += 2;
                } else {
                  s1 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c570);
                  }
                }
                if (s1 !== peg$FAILED) {
                  peg$savedPos = s0;
                  s1 = peg$c571();
                }
                s0 = s1;
                if (s0 === peg$FAILED) {
                  s0 = peg$currPos;
                  if (input.substr(peg$currPos, 3) === peg$c572) {
                    s1 = peg$c572;
                    peg$currPos += 3;
                  } else {
                    s1 = peg$FAILED;
                    if (peg$silentFails === 0) {
                      peg$fail(peg$c573);
                    }
                  }
                  if (s1 === peg$FAILED) {
                    if (input.substr(peg$currPos, 2) === peg$c574) {
                      s1 = peg$c574;
                      peg$currPos += 2;
                    } else {
                      s1 = peg$FAILED;
                      if (peg$silentFails === 0) {
                        peg$fail(peg$c575);
                      }
                    }
                  }
                  if (s1 !== peg$FAILED) {
                    peg$savedPos = s0;
                    s1 = peg$c576();
                  }
                  s0 = s1;
                  if (s0 === peg$FAILED) {
                    s0 = peg$currPos;
                    if (input.charCodeAt(peg$currPos) === 9508) {
                      s1 = peg$c577;
                      peg$currPos++;
                    } else {
                      s1 = peg$FAILED;
                      if (peg$silentFails === 0) {
                        peg$fail(peg$c578);
                      }
                    }
                    if (s1 !== peg$FAILED) {
                      s2 = peg$parsebitmask();
                      if (s2 !== peg$FAILED) {
                        s3 = peg$parseopOpen();
                        if (s3 === peg$FAILED) {
                          s3 = peg$parseopClose();
                        }
                        if (s3 !== peg$FAILED) {
                          peg$savedPos = s0;
                          s1 = peg$c579(s2, s3);
                          s0 = s1;
                        } else {
                          peg$currPos = s0;
                          s0 = peg$FAILED;
                        }
                      } else {
                        peg$currPos = s0;
                        s0 = peg$FAILED;
                      }
                    } else {
                      peg$currPos = s0;
                      s0 = peg$FAILED;
                    }
                    if (s0 === peg$FAILED) {
                      s0 = peg$currPos;
                      if (input.charCodeAt(peg$currPos) === 9508) {
                        s1 = peg$c577;
                        peg$currPos++;
                      } else {
                        s1 = peg$FAILED;
                        if (peg$silentFails === 0) {
                          peg$fail(peg$c578);
                        }
                      }
                      if (s1 !== peg$FAILED) {
                        s2 = peg$parseopOpen();
                        if (s2 === peg$FAILED) {
                          s2 = peg$parseopClose();
                          if (s2 === peg$FAILED) {
                            if (input.charCodeAt(peg$currPos) === 124) {
                              s2 = peg$c351;
                              peg$currPos++;
                            } else {
                              s2 = peg$FAILED;
                              if (peg$silentFails === 0) {
                                peg$fail(peg$c352);
                              }
                            }
                            if (s2 === peg$FAILED) {
                              if (input.charCodeAt(peg$currPos) === 8214) {
                                s2 = peg$c542;
                                peg$currPos++;
                              } else {
                                s2 = peg$FAILED;
                                if (peg$silentFails === 0) {
                                  peg$fail(peg$c543);
                                }
                              }
                            }
                          }
                        }
                        if (s2 !== peg$FAILED) {
                          peg$savedPos = s0;
                          s1 = peg$c568(s2);
                          s0 = s1;
                        } else {
                          peg$currPos = s0;
                          s0 = peg$FAILED;
                        }
                      } else {
                        peg$currPos = s0;
                        s0 = peg$FAILED;
                      }
                      if (s0 === peg$FAILED) {
                        s0 = peg$currPos;
                        if (input.charCodeAt(peg$currPos) === 9508) {
                          s1 = peg$c577;
                          peg$currPos++;
                        } else {
                          s1 = peg$FAILED;
                          if (peg$silentFails === 0) {
                            peg$fail(peg$c578);
                          }
                        }
                        if (s1 !== peg$FAILED) {
                          peg$savedPos = s0;
                          s1 = peg$c563();
                        }
                        s0 = s1;
                      }
                    }
                  }
                }
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseexpBracketContents() {
            var s0, s1, s2, s3, s4;
            var key = peg$currPos * 151 + 149, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parseexp();
            if (s1 !== peg$FAILED) {
              s2 = peg$currPos;
              peg$silentFails++;
              if (input.charCodeAt(peg$currPos) === 9474) {
                s3 = peg$c580;
                peg$currPos++;
              } else {
                s3 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c581);
                }
              }
              if (s3 === peg$FAILED) {
                if (input.charCodeAt(peg$currPos) === 8739) {
                  s3 = peg$c582;
                  peg$currPos++;
                } else {
                  s3 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c583);
                  }
                }
              }
              peg$silentFails--;
              if (s3 === peg$FAILED) {
                s2 = void 0;
              } else {
                peg$currPos = s2;
                s2 = peg$FAILED;
              }
              if (s2 !== peg$FAILED) {
                peg$savedPos = s0;
                s1 = peg$c328(s1);
                s0 = s1;
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            if (s0 === peg$FAILED) {
              s0 = peg$currPos;
              s1 = [];
              s2 = peg$currPos;
              s3 = peg$parseexp();
              if (s3 !== peg$FAILED) {
                if (input.charCodeAt(peg$currPos) === 9474) {
                  s4 = peg$c580;
                  peg$currPos++;
                } else {
                  s4 = peg$FAILED;
                  if (peg$silentFails === 0) {
                    peg$fail(peg$c581);
                  }
                }
                if (s4 !== peg$FAILED) {
                  s3 = [s3, s4];
                  s2 = s3;
                } else {
                  peg$currPos = s2;
                  s2 = peg$FAILED;
                }
              } else {
                peg$currPos = s2;
                s2 = peg$FAILED;
              }
              if (s2 !== peg$FAILED) {
                while (s2 !== peg$FAILED) {
                  s1.push(s2);
                  s2 = peg$currPos;
                  s3 = peg$parseexp();
                  if (s3 !== peg$FAILED) {
                    if (input.charCodeAt(peg$currPos) === 9474) {
                      s4 = peg$c580;
                      peg$currPos++;
                    } else {
                      s4 = peg$FAILED;
                      if (peg$silentFails === 0) {
                        peg$fail(peg$c581);
                      }
                    }
                    if (s4 !== peg$FAILED) {
                      s3 = [s3, s4];
                      s2 = s3;
                    } else {
                      peg$currPos = s2;
                      s2 = peg$FAILED;
                    }
                  } else {
                    peg$currPos = s2;
                    s2 = peg$FAILED;
                  }
                }
              } else {
                s1 = peg$FAILED;
              }
              if (s1 !== peg$FAILED) {
                s2 = peg$parseexp();
                if (s2 !== peg$FAILED) {
                  peg$savedPos = s0;
                  s1 = peg$c584(s1, s2);
                  s0 = s1;
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
              if (s0 === peg$FAILED) {
                s0 = peg$currPos;
                s1 = [];
                s2 = peg$currPos;
                s3 = peg$parseexp();
                if (s3 !== peg$FAILED) {
                  if (input.charCodeAt(peg$currPos) === 8739) {
                    s4 = peg$c582;
                    peg$currPos++;
                  } else {
                    s4 = peg$FAILED;
                    if (peg$silentFails === 0) {
                      peg$fail(peg$c583);
                    }
                  }
                  if (s4 !== peg$FAILED) {
                    s3 = [s3, s4];
                    s2 = s3;
                  } else {
                    peg$currPos = s2;
                    s2 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s2;
                  s2 = peg$FAILED;
                }
                if (s2 !== peg$FAILED) {
                  while (s2 !== peg$FAILED) {
                    s1.push(s2);
                    s2 = peg$currPos;
                    s3 = peg$parseexp();
                    if (s3 !== peg$FAILED) {
                      if (input.charCodeAt(peg$currPos) === 8739) {
                        s4 = peg$c582;
                        peg$currPos++;
                      } else {
                        s4 = peg$FAILED;
                        if (peg$silentFails === 0) {
                          peg$fail(peg$c583);
                        }
                      }
                      if (s4 !== peg$FAILED) {
                        s3 = [s3, s4];
                        s2 = s3;
                      } else {
                        peg$currPos = s2;
                        s2 = peg$FAILED;
                      }
                    } else {
                      peg$currPos = s2;
                      s2 = peg$FAILED;
                    }
                  }
                } else {
                  s1 = peg$FAILED;
                }
                if (s1 !== peg$FAILED) {
                  s2 = peg$parseexp();
                  if (s2 !== peg$FAILED) {
                    peg$savedPos = s0;
                    s1 = peg$c585(s1, s2);
                    s0 = s1;
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function peg$parseabsoluteValue() {
            var s0, s1, s2, s3, s4;
            var key = peg$currPos * 151 + 150, cached = peg$resultsCache[key];
            if (cached) {
              peg$currPos = cached.nextPos;
              return cached.result;
            }
            s0 = peg$currPos;
            s1 = peg$parseopAbs();
            if (s1 !== peg$FAILED) {
              if (input.charCodeAt(peg$currPos) === 40) {
                s2 = peg$c281;
                peg$currPos++;
              } else {
                s2 = peg$FAILED;
                if (peg$silentFails === 0) {
                  peg$fail(peg$c282);
                }
              }
              if (s2 !== peg$FAILED) {
                s3 = peg$parseexp();
                if (s3 !== peg$FAILED) {
                  if (input.charCodeAt(peg$currPos) === 41) {
                    s4 = peg$c272;
                    peg$currPos++;
                  } else {
                    s4 = peg$FAILED;
                    if (peg$silentFails === 0) {
                      peg$fail(peg$c273);
                    }
                  }
                  if (s4 !== peg$FAILED) {
                    peg$savedPos = s0;
                    s1 = peg$c586(s1, s3);
                    s0 = s1;
                  } else {
                    peg$currPos = s0;
                    s0 = peg$FAILED;
                  }
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            } else {
              peg$currPos = s0;
              s0 = peg$FAILED;
            }
            if (s0 === peg$FAILED) {
              s0 = peg$currPos;
              s1 = peg$parseopAbs();
              if (s1 !== peg$FAILED) {
                s2 = peg$parseoperand();
                if (s2 !== peg$FAILED) {
                  peg$savedPos = s0;
                  s1 = peg$c587(s1, s2);
                  s0 = s1;
                } else {
                  peg$currPos = s0;
                  s0 = peg$FAILED;
                }
              } else {
                peg$currPos = s0;
                s0 = peg$FAILED;
              }
            }
            peg$resultsCache[key] = { nextPos: peg$currPos, result: s0 };
            return s0;
          }
          function label(lbl, val) {
            return { [lbl]: val };
          }
          function nestRight(lbl, lis) {
            var ret = lis[0];
            lis = lis.slice(1);
            for (var elem in lis) {
              ret = label(lbl, [ret, lis[elem]]);
            }
            return ret;
          }
          function nestRight2(lbl, lis) {
            var ret = lis[0][0];
            var sym = lis[0][1];
            for (var i = 1; i < lis.length; i++) {
              if (i == lis.length - 1) {
                ret = label(lbl, { symbol: sym, of: [ret, lis[i]] });
              } else {
                ret = label(lbl, { symbol: sym, of: [ret, lis[i][0]] });
                sym = lis[i][1];
              }
            }
            return ret;
          }
          function replaceMap(sources, targets, chars) {
            if (typeof sources === "string") {
              sources = sources.split("");
            }
            if (typeof targets === "string") {
              targets = targets.split("");
            }
            if (typeof chars === "string") {
              chars = chars.split("");
            }
            return chars.map((c) => targets[sources.indexOf(c)]).join("");
          }
          function flatten(a) {
            var aFlat = [];
            a.forEach((e) => {
              if (Array.isArray(e)) {
                e.forEach((i) => aFlat.push(i));
              } else {
                aFlat.push(e);
              }
            });
            return aFlat;
          }
          function getIntervalIntent(open, close) {
            switch (open) {
              case "(":
                return close == "]" ? "open-closed-interval" : "";
              case "[":
                return close == "]" ? "closed-interval" : close == "[" || close == ")" ? "closed-open-interval" : "";
              case "]":
                return close == "]" ? "open-closed-interval" : close == "[" ? "open-interval" : "";
            }
            return "";
          }
          function getBracketedInterval(op, e, cl) {
            var intent = getIntervalIntent(op, cl);
            if (!intent)
              e = { atoms: { chars: flatten(e).join("") } };
            return { bracketed: { open: op, close: cl, intent, content: e } };
          }
          peg$result = peg$startRuleFunction();
          if (peg$result !== peg$FAILED && peg$currPos === input.length) {
            return peg$result;
          } else {
            if (peg$result !== peg$FAILED && peg$currPos < input.length) {
              peg$fail(peg$endExpectation());
            }
            throw peg$buildStructuredError(
              peg$maxFailExpected,
              peg$maxFailPos < input.length ? input.charAt(peg$maxFailPos) : null,
              peg$maxFailPos < input.length ? peg$computeLocation(peg$maxFailPos, peg$maxFailPos + 1) : peg$computeLocation(peg$maxFailPos, peg$maxFailPos)
            );
          }
        }
        root.ummlParser = {
          SyntaxError: peg$SyntaxError,
          parse: peg$parse
        };
      })(globalThis);
      module.exports = {
        parse: globalThis.ummlParser.parse
      };
    }
  });

  // unicodemathml-1.0.7/package/unicodemathml.js
  var require_unicodemathml = __commonJS({
    "unicodemathml-1.0.7/package/unicodemathml.js"(exports, module) {
      var ummlParser = require_unicodemathml_parser();
      var autoBuildUp = false;
      var emitDefaultIntents;
      var fTeX = false;
      var ksi = false;
      var output_trace;
      var selanchor;
      var selfocus;
      var testing;
      var ummlConfig;
      var useMfenced = 0;
      var defaultConfiguration = {
        splitInput: true,
        resolveControlWords: true,
        displaystyle: false,
        debug: false,
        caching: true,
        tracing: false,
        forceMathJax: false,
        defaultIntents: true,
        speakSelectionEnds: false,
        displayBrailleItalic: false,
        doubleStruckMode: "us-tech",
        transposeChar: "T"
      };
      function escapeHTMLSpecialChars(str) {
        const replacements = { "&": "&amp;", "<": "&lt;", ">": "&gt;" };
        return str.replace(/[&<>]/g, (tag) => {
          return replacements[tag] || tag;
        });
      }
      var overBrackets = "\u23B4\u23DC\u23DE\u23E0\xAF";
      var underBrackets = "\u23B5\u23DD\u23DF\u23E1";
      var unicodeFractions = {
        "\xBD": [1, 2],
        "\u2153": [1, 3],
        "\u2154": [2, 3],
        "\xBC": [1, 4],
        "\xBE": [3, 4],
        "\u2155": [1, 5],
        "\u2156": [2, 5],
        "\u2157": [3, 5],
        "\u2158": [4, 5],
        "\u2159": [1, 6],
        "\u215A": [5, 6],
        "\u2150": [1, 7],
        "\u215B": [1, 8],
        "\u215C": [3, 8],
        "\u215D": [5, 8],
        "\u215E": [7, 8],
        "\u2151": [1, 9],
        "\u2189": [0, 3],
        "\u2152": [1, 10]
      };
      var negs = {
        // Negative operators
        "<": "\u226E",
        // /<
        "=": "\u2260",
        // /=
        ">": "\u226F",
        // />
        "~": "\u2241",
        // /\sim
        "\u2203": "\u2204",
        // /\exists
        "\u2208": "\u2209",
        // /\in
        "\u220B": "\u220C",
        // /\ni
        "\u223C": "\u2241",
        // /\sim
        "\u2243": "\u2244",
        // /\simeq
        "\u2245": "\u2247",
        // /\cong
        "\u2248": "\u2249",
        // /\approx
        "\u224D": "\u226D",
        // /\asymp
        "\u2261": "\u2262",
        // /\equiv
        "\u2264": "\u2270",
        // /\le
        "\u2265": "\u2271",
        // /\ge
        "\u2276": "\u2278",
        // /\lessgtr
        "\u2277": "\u2279",
        // /\gtrless
        "\u227A": "\u2280",
        // /\prec
        "\u227B": "\u2281",
        // /\succ
        "\u2225": "\u2226",
        // /\nparallel
        "\u2AAF": "\u2AB1",
        // /\preceq
        "\u2AB0": "\u2AB2",
        // /\succeq
        "\u2282": "\u2284",
        // /\subset
        "\u2283": "\u2285",
        // /\supset
        "\u2286": "\u2288",
        // /\subseteq
        "\u2287": "\u2289",
        // /\supseteq
        "\u2291": "\u22E2",
        // /\sqsubseteq
        "\u2292": "\u22E3"
        // /\sqsupseteq
      };
      var indicDigits = ["\u0660", "\u0661", "\u0662", "\u0663", "\u0664", "\u0665", "\u0666", "\u0667", "\u0668", "\u0669"];
      var digitSuperscripts = "\u2070\xB9\xB2\xB3\u2074\u2075\u2076\u2077\u2078\u2079";
      var digitSubscripts = "\u2080\u2081\u2082\u2083\u2084\u2085\u2086\u2087\u2088\u2089";
      function foldMathItalic(code) {
        if (code == 8462) return "h";
        if (code < 119860 || code > 119911) return "";
        code += 65 - 119860;
        if (code > 90) code += 97 - 90 - 1;
        return String.fromCodePoint(code);
      }
      function getFencedOps(value) {
        let opClose = value.getAttribute("close");
        let opOpen = value.getAttribute("open");
        let opSeparators = value.getAttribute("separators");
        if (!opClose)
          opClose = ")";
        if (!opOpen)
          opOpen = "(";
        if (!opSeparators)
          opSeparators = ",";
        return [opClose, opOpen, opSeparators];
      }
      function getNonBlankChar(tex, i) {
        while (tex[i] == " ")
          i++;
        return getCh(tex, i);
      }
      function getUnicodeFraction(chNum, chDenom) {
        if (chNum.length == 1) {
          if (chDenom == "10" && chNum == "1")
            return "\u2152";
          if (chDenom.length <= 2) {
            for (const [key, val] of Object.entries(unicodeFractions)) {
              if (chNum == val[0] && chDenom == val[1])
                return key;
            }
          }
        }
        let n;
        let result = "";
        for (let i = 0; i < chNum.length; i++, result += digitSuperscripts[n]) {
          n = chNum.codePointAt(i) - 48;
          if (n < 0 || n > 9)
            return "";
        }
        result += "\u2044";
        for (let i = 0; i < chDenom.length; i++, result += digitSubscripts[n]) {
          n = chDenom.codePointAt(i) - 48;
          if (n < 0 || n > 9)
            return "";
        }
        return result;
      }
      var uniSpaces = ["\u200B", "\u200A", "\u200A\u200A", "\u2009", "\u205F", "\u2005", "\u2004", "\u2004\u200A", "", "\u2002", "", "", "", "", "", "", "", "", "\u2003"];
      var spaceWidths = ["0", "veryverythinmathspace", "verythinmathspace", "thinmathspace", "mediummathspace", "thickmathspace", "verythickmathspace", "veryverythickmathspace", null, "0.5em", null, null, null, null, null, null, null, null, "1em"];
      var mathStyles = [
        "mup",
        "mbfit",
        "mscr",
        "mbfscr",
        "mfrak",
        "Bbb",
        "mbffrak",
        "mitBbb",
        "mbfsans",
        "mitsans",
        "mbfitsans",
        "mbf",
        "mit",
        "msans",
        "mtt",
        "misol",
        "minit",
        "mtail",
        "mloop",
        "mstrc",
        "mrhnd",
        "mchan"
      ];
      var anCodesEng = [
        // 0      1       2       3        4        5       6        7
        "mbf",
        "mit",
        "mbfit",
        "mscr",
        "mbfscr",
        "mfrak",
        "Bbb",
        "mbffrak",
        // 8         9          10          11        12
        "msans",
        "mbfsans",
        "mitsans",
        "mbfitsans",
        "mtt"
      ];
      var anCodesGr = [
        "mbf",
        "mit",
        "mbfit",
        "mbfsans",
        "mbfitsans"
      ];
      var anCodesDg = [
        "mbf",
        "Bbb",
        "msans",
        "mbfsans",
        "mtt"
      ];
      var letterLikeSymbols = {
        "\u2102": [6, "C"],
        "\u210A": [3, "g"],
        "\u210B": [3, "H"],
        "\u210C": [5, "H"],
        "\u210D": [6, "H"],
        "\u210E": [1, "h"],
        "\u2110": [3, "I"],
        "\u2111": [5, "I"],
        "\u2112": [3, "L"],
        "\u2115": [6, "N"],
        "\u2119": [6, "P"],
        "\u211A": [6, "Q"],
        "\u211B": [3, "R"],
        "\u211C": [5, "R"],
        "\u211D": [6, "R"],
        "\u2124": [6, "Z"],
        "\u2128": [5, "Z"],
        "\u212C": [3, "B"],
        "\u212D": [5, "C"],
        "\u212F": [3, "e"],
        "\u2130": [3, "E"],
        "\u2131": [3, "F"],
        "\u2133": [3, "M"],
        "\u2134": [3, "o"]
      };
      var mathvariants = {
        // MathML mathvariant values to TeX unicode-math names in unimath-symbols.pdf
        // along with proposed 'TeX' names for the Arabic math styles (isolated, ...).
        "normal": "mup",
        "bold": "mbf",
        "italic": "mit",
        "bold-italic": "mbfit",
        "double-struck": "Bbb",
        "bold-fraktur": "mbffrak",
        "script": "mscr",
        "bold-script": "mbfscr",
        "fraktur": "mfrak",
        "sans-serif": "msans",
        "bold-sans-serif": "mbfsans",
        "sans-serif-italic": "mitsans",
        "sans-serif-bold-italic": "mbfitsans",
        "monospace": "mtt",
        "isolated": "misol",
        "initial": "minit",
        "tailed": "mtail",
        "looped": "mloop",
        "stretched": "mstrc",
        "roundhand": "mrhnd",
        "chancery": "mchan"
      };
      var matrixIntents = {
        "\u24A8": ":parenthesized-matrix",
        "\u24B1": ":determinant",
        "\u24A9": ":normed-matrix",
        "\u24E2": ":bracketed-matrix",
        "\u24C8": ":curly-braced-matrix"
      };
      var symbolClasses = {
        "\u25AD": "box",
        "\u0304": "top",
        "\u2581": "bottom",
        "\u25A2": "roundedbox",
        "\u25EF": "circle",
        "\u27CC": "longdiv",
        "\u20E7": "actuarial",
        "\u2B2D": "circle",
        "\u2571": "cancel",
        "\u2572": "bcancel",
        "\u2573": "xcancel"
      };
      var maskClasses = {
        1: "top",
        2: "bottom",
        4: "left",
        8: "right",
        16: "horizontalstrike",
        32: "verticalstrike",
        64: "downdiagonalstrike",
        128: "updiagonalstrike"
      };
      function inRange(ch0, ch, ch1) {
        return ch >= ch0 && ch <= ch1 && ch.length == ch0.length;
      }
      function isAlphanumeric(ch) {
        return /[\w]/.test(ch) && ch != "_" || ch >= "\u3018" || isGreek(ch) || inRange("\u2102", ch, "\u2149");
      }
      function isAsciiAlphabetic(ch) {
        return /[A-Za-z]/.test(ch);
      }
      function isAsciiDigit(ch) {
        return inRange("0", ch, "9");
      }
      function isDoubleStruck(ch) {
        return inRange("\u2145", ch, "\u2149");
      }
      function isGreek(ch) {
        return inRange("\u0391", ch, "\u03F5");
      }
      function isIntegral(op) {
        return inRange("\u222B", op, "\u2233") || op == "\u2A0C";
      }
      function isLcGreek(ch) {
        return inRange("\u03B1", ch, "\u03F5");
      }
      function isMathML(unicodemath) {
        return unicodemath.startsWith("<math") || unicodemath.startsWith("<mml:math") || unicodemath.startsWith("<m:math");
      }
      function isOpenDelimiter(op) {
        return "([{\u27E8\u3016\u2308\u230A\u2772\u27E6\u27E8\u27EA\u27EC\u27EE\u2983\u2985\u2987\u2989\u298B\u298D\u298F\u2991\u2993\u2995\u2997\u29D8\u29DA\u29FC".includes(op);
      }
      function isTranspose(value) {
        return Array.isArray(value) && value[0].atoms && Array.isArray(value[0].atoms) && value[0].atoms[0].chars && value[0].atoms[0].chars == "\u22BA";
      }
      function removeOuterParens(ret) {
        if (ret[0] == "(") {
          let cParen = 1;
          for (let i = 1; i < ret.length - 1; i++) {
            if (ret[i] == "(")
              cParen++;
            else if (ret[i] == ")")
              cParen--;
            if (!cParen)
              break;
          }
          if (cParen == 1 && ret[ret.length - 1] == ")")
            ret = ret.substring(1, ret.length - 1);
        }
        return ret;
      }
      function hasEqLabel(node) {
        if (node.nodeName != "mtable")
          return false;
        node = node.firstElementChild;
        return node.nodeName == "mlabeledtr" || node.firstElementChild.getAttribute("intent") == ":equation-label";
      }
      function getMacro(s, i) {
        if (s[i] == "\u24DC" && s[i + 1] == "\\") {
          let cw = "";
          let j;
          for (j = i + 2; isAsciiAlphabetic(s[j]) && j < s.length; j++)
            cw += s[j];
          while (s[j] == " ")
            j++;
          let k = s.indexOf("{", j);
          k = findClosingBrace(s, k + 1);
          if (k != -1) {
            let body;
            if (s[j] == "#" || s[j] == "[")
              body = "\u24DC" + s.substring(j, k + 1);
            else
              body = s.substring(j + 1, k);
            if (!testing)
              console.log("cw: " + cw + ", body: " + body + ", k: " + k);
            return [cw, body, k + 1];
          }
        }
        return [""];
      }
      function applyMacro(tex, i) {
        let k, j;
        let cArg = 0;
        if (tex[i] == "[") {
          cArg = tex[i + 1];
          if (tex[i + 2] != "]")
            return "";
          k = i + 3;
        } else {
          for (k = i; k < tex.length && tex[k] != "{"; k++) {
            if (tex[k] == "#") {
              if (cArg < 9)
                cArg++;
              k++;
            }
          }
        }
        if (tex[k] != "{")
          return "";
        j = findClosingBrace(tex, k + 1);
        if (j == -1)
          return "";
        let macro = tex.substring(k + 1, j);
        i = j + 1;
        let args = [];
        for (j = 0; j < cArg && i < tex.length; j++) {
          let arg = "";
          while (tex[i] == " ")
            i++;
          if (tex[i] == "{") {
            k = findClosingBrace(tex, i + 1);
            if (k == -1)
              return ["", 0];
            arg = tex.substring(i + 1, k);
            i = k + 1;
          } else if (tex[i] == "\u24DD") {
            i++;
          } else {
            arg = getCh(tex, i);
            i += arg.length;
          }
          args[j] = arg;
        }
        for (j = args.length; j < cArg; j++)
          args[j] = "";
        let val = "";
        for (k = 0; k < macro.length; k++) {
          if (macro[k] == "#") {
            k++;
            val += args[macro[k] - 1];
          } else {
            val += macro[k];
          }
        }
        return [val, i];
      }
      function checkCardinalityIntent(intent, miContent) {
        if (intent) {
          if (intent[0] == "\u24D2")
            intent = "cardinality" + intent.substring(1);
          if (miContent && intent.startsWith("cardinality"))
            intent = "cardinality(" + miContent + ")";
        }
        return intent;
      }
      function checkSpace(i, node, ret) {
        if (i && node.nodeName == "mrow" && node.firstElementChild && node.firstElementChild.nodeName == "mi" && isAsciiAlphabetic(node.firstElementChild.textContent[0]) && isAlphanumeric(ret[ret.length - 1])) {
          return " ";
        }
        return "";
      }
      function getMathMLDOM(mathML) {
        if (mathML.startsWith("<mml:math") || mathML.startsWith("<m:math"))
          mathML = removeMmlPrefixes(mathML);
        const parser = new DOMParser();
        return parser.parseFromString(mathML, "application/xml");
      }
      function foldSupDigit(char) {
        switch (char) {
          case "\xB9":
            return "1";
          case "\xB2":
            return "2";
          case "\xB3":
            return "3";
        }
        if (inRange("\u2070", char, "\u2079") && !inRange("\u2071", char, "\u2073"))
          return String.fromCodePoint(char.codePointAt(0) - 8256);
        return "";
      }
      function foldMathAlphanumeric(code, ch) {
        if (code < 119808) {
          if (code >= 8450) {
            let letterLikeSymbol = letterLikeSymbols[ch];
            if (letterLikeSymbol)
              return [anCodesEng[letterLikeSymbol[0]], letterLikeSymbol[1]];
          }
          return isAsciiAlphabetic(ch) || isGreek(ch) ? ["mup", ch] : ["", ch];
        }
        if (code > 120831)
          return ["", ch];
        let anCode = "";
        code -= 119808;
        if (code < 13 * 52) {
          anCode = anCodesEng[Math.floor(code / 52)];
          code %= 52;
          if (code >= 26) {
            code += 6;
          }
          return [anCode, String.fromCodePoint(code + 65)];
        }
        code -= 13 * 52;
        if (code < 4) {
          if (code > 2)
            return ["", " "];
          return ["mit", code ? "\u0237" : "\u0131"];
        }
        code -= 4;
        if (code < 5 * 58) {
          anCode = anCodesGr[Math.floor(code / 58)];
          code = code % 58 + 913;
          if (code <= 938) {
            if (code == 930)
              code = 1012;
            if (code == 938)
              code = 8711;
          } else {
            code += 6;
            if (code >= 970 && code <= 977) {
              return [anCode, "\u2202\u03F5\u03D1\u03F0\u03D5\u03F1\u03D6"[code - 970]];
            }
          }
          return [anCode, String.fromCodePoint(code)];
        }
        code -= 5 * 58;
        if (code < 4) {
          if (code > 1)
            return ["", " "];
          return ["mbf", code ? "\u03DD" : "\u03DC"];
        }
        code -= 4;
        anCode = anCodesDg[Math.floor(code / 10)];
        code = 48 + code % 10;
        return [anCode, String.fromCodePoint(code)];
      }
      function needParens(ret) {
        let cch = ret.length;
        let ch1;
        for (let i = 0; i < cch; i++) {
          if (ret[i] == "(" && i < cch - 1) {
            let j = ret.indexOf(")", i + 1);
            if (j > 0) {
              i = j;
              continue;
            }
            return true;
          }
          if (ret.codePointAt(i) > 65535) {
            i++;
            continue;
          }
          if (ret[i] == " " && (ch1 == "^" || ch1 == "_") || isAlphanumeric(ret[i]) || ret[i] == "\u2211") {
            continue;
          }
          if (!digitSuperscripts.includes(ret[i]) && !isPrime(ret[i]) && !digitSubscripts.includes(ret[i]) && !"\u2061\u221E\u2B0C!^_\u24B6\u24BB".includes(ret[i]) && (i || ret[i] != "\u2212")) {
            return true;
          }
          ch1 = ret[i];
        }
        return false;
      }
      function needBeginEnd(node) {
        let cChild = node.childElementCount;
        if (cChild <= 1)
          return false;
        let prevOpHat = false;
        for (let i = 0; i < cChild; i++) {
          let nodeI = node.children[i];
          if (nodeI.nodeName == "mo") {
            let op = nodeI.textContent;
            if (op == "^") {
              prevOpHat = true;
              continue;
            }
            if (op != "(" && op != ")" && (op != "\u2212" || !prevOpHat))
              return true;
          }
          prevOpHat = false;
        }
        return false;
      }
      function removeMmlPrefixes(mathML) {
        let prefix;
        if (mathML.startsWith("<m:"))
          prefix = "m:";
        else if (mathML.startsWith("<mml:"))
          prefix = "mml:";
        else
          return;
        let j = 0;
        let mathML1 = "<math";
        for (let i = 5 + prefix.length; i < mathML.length; i = j + prefix.length) {
          j = mathML.indexOf(prefix, i);
          if (j < 0)
            j = mathML.length;
          mathML1 += mathML.substring(i, j);
        }
        return mathML1;
      }
      function isPrime(ch) {
        return "\u2032\u2033\u2034\u2057	".includes(ch);
      }
      function processPrimes(primes) {
        switch (primes) {
          case 4:
            return "\u2057";
          case 3:
            return "\u2034";
          case 2:
            return "\u2033";
          default:
            return "\u2032".repeat(primes);
        }
      }
      function isMathMLObject(value, ignoreIntent) {
        const objs = [
          "mfrac",
          "msqrt",
          "mroot",
          "menclose",
          "msup",
          "msub",
          "munderover",
          "msubsup",
          "mover",
          "munder",
          "mpadded",
          "mphantom",
          "multiscripts"
        ];
        if (value && value.nodeName == "mrow") {
          if (!ignoreIntent && value.hasAttribute("intent")) {
            let intent = value.getAttribute("intent");
            if (intent == ":function" || intent == ":fenced" || intent.indexOf("integral") != -1 || intent.startsWith(":n-ary") || intent.startsWith("binomial-coefficient"))
              return true;
          }
          if (value.childElementCount == 1)
            value = value.parentElement;
        }
        return value ? objs.includes(value.nodeName) : false;
      }
      function hasSingleMrow(value) {
        return Array.isArray(value) && value.length == 1 && value[0].mrow;
      }
      function codeAt(chars, i) {
        let code = chars.codePointAt(i);
        if (code >= 56320 && code <= 57343)
          code = chars.codePointAt(i - 1);
        return code;
      }
      function getCh(str, i) {
        let ch = str[i];
        if (ch < "\uD800" || ch > "\uDFFF")
          return ch;
        if (ch < "\uDC00") {
          let ch12 = str[i + 1];
          return ch12 && ch12 >= "\uDC00" && ch12 <= "\uDFFF" ? ch + ch12 : ch;
        }
        let ch1 = str[i - 1];
        return ch1 && ch1 >= "\uD800" && ch1 <= "\uBFFF" ? ch1 + ch : ch;
      }
      function getChars(value) {
        let chars = "";
        let n = 1;
        let primes;
        let val = value;
        if (Array.isArray(value)) {
          n = value.length;
          val = val[0];
          if (Array.isArray(val))
            val = val[0];
        }
        for (let i = 0; i < n; val = value[++i]) {
          if (val.script)
            val = val.script.base;
          if (val.primed) {
            primes = val.primed.primes;
            val = val.primed.base;
          }
          if (val.atoms) {
            val = val.atoms;
            if (Array.isArray(val))
              val = val[0];
            chars += primes ? val.chars + processPrimes(primes) : val.chars;
          } else if (val.number)
            chars = val.number;
          if (n == 1)
            break;
        }
        return chars ? chars : "";
      }
      function getChD(value) {
        let chars = getChars(value);
        if (!chars)
          return "";
        let chD = getCh(chars, 0);
        return "d\u2146\u2202\u{1D451}\u{1D715}".includes(chD) ? chD : "";
      }
      var abjad = [
        0,
        1,
        -1,
        21,
        22,
        2,
        7,
        23,
        3,
        24,
        19,
        6,
        14,
        20,
        17,
        25,
        8,
        26,
        15,
        27,
        -1,
        -1,
        -1,
        -1,
        -1,
        -1,
        16,
        18,
        10,
        11,
        12,
        13,
        4,
        5,
        -1,
        9
      ];
      var dottedChars = "\u066E\u06BA\u06A1\u066F";
      var letterlikeDoubleStruck = { "C": "\u2102", "H": "\u210D", "N": "\u2115", "P": "\u2119", "Q": "\u211A", "R": "\u211D", "Z": "\u2124" };
      var letterlikeFraktur = { "C": "\u212D", "H": "\u210C", "I": "\u2111", "R": "\u211C", "Z": "\u2128" };
      var letterlikeScript = { "B": "\u212C", "E": "\u2130", "F": "\u2131", "H": "\u210B", "I": "\u2110", "L": "\u2112", "M": "\u2133", "R": "\u211B", "e": "\u212F", "g": "\u210A", "o": "\u2134" };
      var missingCharMask = [4110942569, 1432950139, 2701658217, 4026531840, 4026531840];
      var offsetsGr = { "\u2202": 51, "\u2207": 25, "\u03F4": 17, "\u03F5": 52, "\u03D1": 53, "\u03F0": 54, "\u03D5": 55, "\u03F1": 56, "\u03D6": 57 };
      var setsAr = ["misol", "minit", "mtail", "mstrc", "mloop", "Bbb"];
      var setsDigit = ["mbf", "Bbb", "msans", "mbfsans", "mtt"];
      var setsEn = ["mbf", "mit", "mbfit", "mscr", "mbfscr", "mfrak", "Bbb", "mbffrak", "msans", "mbfsans", "mitsans", "mbfitsans", "mtt"];
      var setsGr = ["mbf", "mit", "mbfit", "mbfsans", "mbfitsans"];
      function getMathAlphanumeric(ch, mathStyle) {
        if (!mathStyle || mathStyle == "mup")
          return ch;
        let code = ch.charCodeAt(0);
        let n;
        if (ch >= "0" && ch <= "9") {
          code += 120782 - 48;
          n = setsDigit.indexOf(mathStyle);
          return n != -1 ? String.fromCodePoint(code + n * 10) : ch;
        }
        if (/[A-Za-z]/.test(ch)) {
          let varsel = "";
          if (mathStyle == "mchan" || mathStyle == "mrhnd") {
            varsel = mathStyle == "mchan" ? "\uFE00" : "\uFE01";
            mathStyle = "mscr";
          }
          let chT = "";
          switch (mathStyle) {
            case "mit":
              if (ch == "h")
                return "\u210E";
              break;
            case "mfrak":
              chT = letterlikeFraktur[ch];
              break;
            case "mscr":
              chT = letterlikeScript[ch];
              break;
            case "Bbb":
              chT = letterlikeDoubleStruck[ch];
              break;
          }
          if (chT)
            return chT + varsel;
          n = setsEn.indexOf(mathStyle);
          if (n == -1)
            return ch;
          code -= 65;
          if (code > 26)
            code -= 6;
          return String.fromCodePoint(code + 52 * n + 119808) + varsel;
        }
        if (ch >= "\u0391" && ch <= "\u03F5" || ch == "\u2202" || ch == "\u2207") {
          if (mathStyle == "mbf") {
            if (ch == "\u03DC")
              return "\u{1D7CA}";
            if (ch == "\u03DD")
              return "\u{1D7CB}";
          }
          n = setsGr.indexOf(mathStyle);
          if (n == -1)
            return ch;
          let code0 = offsetsGr[ch];
          if (code0) {
            code = code0;
          } else {
            code -= 913;
            if (code > 25)
              code -= 6;
          }
          return String.fromCodePoint(code + 58 * n + 120488);
        }
        if (code < 1575)
          return ch == "\u0131" ? "\u{1D6A4}" : ch == "\u0237" ? "\u{1D6A5}" : ch;
        if (code > 1722)
          return ch;
        n = setsAr.indexOf(mathStyle);
        if (n == -1)
          return ch;
        if (code <= 1610) {
          code = abjad[code - 1575];
          if (code == -1)
            return ch;
        } else {
          code = dottedChars.indexOf(ch);
          if (code == -1)
            return ch;
          code += 28;
        }
        if (mathStyle == "misol") {
          if (code == 4)
            n = 1;
        } else if (1 << code & missingCharMask[n - 1])
          return ch;
        return String.fromCodePoint(32 * n + code + 126464);
      }
      (function(root) {
        "use strict";
        function debugGroup(s) {
          if (testing)
            return;
          if (ummlConfig && ummlConfig.debug) {
            if (s != null) {
              console.group(s);
            } else {
              console.groupEnd();
            }
          }
        }
        function debugLog(x) {
          if (!testing && ummlConfig && ummlConfig.debug)
            console.log(x);
        }
        const controlWords = {
          // From tech-note Appendix B. Character Keywords and Properties updated
          // with the Microsoft math autocorrect list and other sources. For a more
          // complete list, see https://texdoc.org/serve/unimath-symbols.pdf/0.
          // Circled and parenthesized numbers index the Examples in the Playground.
          // E.g., \Faraday gives ⑭, which inserts the fourteenth Example: 𝛁⨯𝐄=−𝜕𝐁/𝜕𝑡.
          // Circled letters are special UnicodeMath operators that build up to
          // bracketed matrices, fractions, absolute values, cardinality, cases,
          // binomial coefficients, etc. Keep list in ASCII order for binary search
          // in getPartialMatches().
          //  Control word      Symbol   Codepoint  Comment
          "2root": "\u221A",
          // 221A
          "3root": "\u221B",
          // 221B
          "4root": "\u221C",
          // 221C
          "Angstrom": "\u212B",
          // 212B
          "Bar": "\u033F",
          // 033F
          "Biconditional": "\u21D4",
          // 21D4
          "Bigl": "",
          "Bigr": "",
          "Bmatrix": "\u24C8",
          // 24C8 (UnicodeMath op)
          "Bumpeq": "\u224E",
          // 224E
          "Cap": "\u22D2",
          // 22D2
          "Colon": "\u2237",
          // 2237
          "Cup": "\u22D3",
          // 22D3
          "Dd": "\u2145",
          // 2145
          "Delta": "\u0394",
          // 0394
          "Deltaeq": "\u225C",
          // 225C
          "Digamma": "\u03DC",
          // 03DC
          "Doteq": "\u2251",
          // 2251
          "Downarrow": "\u21D3",
          // 21D3
          "Faraday": "\u246D",
          // 2470 (𝛁⨯𝐄=−𝜕𝐁/𝜕𝑡)
          "Fourier": "\u2464",
          // 2464 (𝑓̂(𝜉)=∫_-∞^∞ 𝑓(𝑥)ⅇ^-2𝜋ⅈ𝑥𝜉 ⅆ𝑥)
          "Gamma": "\u0393",
          // 0393
          "Im": "\u2111",
          // 2111
          "Implication": "\u21D2",
          // 21D2
          "Implies": "\u21D2",
          // 21D2
          "Intersection": "\u22C2",
          // 22C2
          "InverseFT": "\u2481",
          // 2481 (LaTeX example)
          "Join": "\u2A1D",
          // 2A1D
          "Lambda": "\u039B",
          // 039B
          "Langle": "\u27EA",
          // 27EA
          "Lbrack": "\u27E6",
          // 27E6
          "Leftarrow": "\u21D0",
          // 21D0
          "Leftrightarrow": "\u21D4",
          // 21D4
          "Lleftarrow": "\u21DA",
          // 21DA
          "Longleftarrow": "\u27F8",
          // 27F8
          "Longleftrightarrow": "\u27FA",
          // 27FA
          "Longrightarrow": "\u27F9",
          // 27F9
          "Lsh": "\u21B0",
          // 21B0
          "Omega": "\u03A9",
          // 03A9
          "Phi": "\u03A6",
          // 03A6
          "Pi": "\u03A0",
          // 03A0
          "Psi": "\u03A8",
          // 03A8
          "Rangle": "\u27EB",
          // 27EB
          "Rbrack": "\u27E7",
          // 27E7
          "Re": "\u211C",
          // 211C
          "Rightarrow": "\u21D2",
          // 21D2
          "Rrightarrow": "\u21DB",
          // 21DB
          "Rsh": "\u21B1",
          // 21B1
          "SHO": "\u247D",
          // 247D (𝑥̈+2𝛾𝑥̇+𝜔²𝑥=0)
          "Sigma": "\u03A3",
          // 03A3
          "Subset": "\u22D0",
          // 22D0
          "Supset": "\u22D1",
          // 22D1
          "Theta": "\u0398",
          // 0398
          "Ubar": "\u0333",
          // 0333
          "Union": "\u22C3",
          // 22C3
          "Uparrow": "\u21D1",
          // 21D1
          "Updownarrow": "\u21D5",
          // 21D5
          "Upsilon": "\u03A5",
          // 03A5
          "VDash": "\u22AB",
          // 22AB
          "Vdash": "\u22A9",
          // 22A9
          "Vert": "\u2016",
          // 2016
          "Vmatrix": "\u24A9",
          // 24A9 (UnicodeMath op)
          "Vvdash": "\u22AA",
          // 22AA
          "Xi": "\u039E",
          // 039E
          "above": "\u2534",
          // 2534
          "abs": "\u249C",
          // 249C (UnicodeMath op)
          "absvalue": "\u2468",
          // 2468 (|𝑥|=Ⓒ("if "𝑥>=&0,&𝑥@"if "𝑥<&0,&-𝑥))
          "acute": "\u0301",
          // 0301
          "adjoint": "\u2020",
          // 2020
          "ain": "\u0639",
          // 0639
          "alef": "\u0627",
          // 0627
          "aleph": "\u2135",
          // 2135
          "alpha": "\u03B1",
          // 03B1
          "amalg": "\u2210",
          // 2210
          "and": "\u2227",
          // 2227
          "angle": "\u2220",
          // 2220
          "angmsd": "\u2221",
          // 2221
          "angrtvb": "\u22BE",
          // 22BE
          "angsph": "\u2222",
          // 2222
          "aoint": "\u2233",
          // 2233
          "approx": "\u2248",
          // 2248
          "approxeq": "\u224A",
          // 224A
          "arc": "\u23DC",
          // 23DC
          "arg": "\u24D0",
          // 24D0 (UnicodeMath op)
          "asmash": "\u2B06",
          // 2B06
          "ast": "\u2217",
          // 2217
          "asymp": "\u224D",
          // 224D
          "atop": "\xA6",
          // 00A6
          "backcolor": "\u2601",
          // 2601
          "backepsilon": "\u03F6",
          // 03F6
          "backsim": "\u223D",
          // 223D
          "backsimeq": "\u22CD",
          // 22CD
          "bar": "\u0305",
          // 0305
          "bcancel": "\u2572",
          // 2572
          "because": "\u2235",
          // 2235
          "beh": "\u0628",
          // 0628
          "begin": "\u3016",
          // 3016
          "belongs": "\u2208",
          // 2208
          "below": "\u252C",
          // 252C
          "beta": "\u03B2",
          // 03B2
          "beth": "\u2136",
          // 2136
          "between": "\u226C",
          // 226C
          "biconditional": "\u2194",
          // 2194
          "bigcap": "\u22C2",
          // 22C2
          "bigcup": "\u22C3",
          // 22C3
          "bigintersection": "\u22C2",
          // 22C2
          "bigodot": "\u2A00",
          // 2A00
          "bigoplus": "\u2A01",
          // 2A01
          "bigotimes": "\u2A02",
          // 2A02
          "bigsqcap": "\u2A05",
          // 2A05
          "bigsqcup": "\u2A06",
          // 2A06
          "bigudot": "\u2A03",
          // 2A03
          "biguplus": "\u2A04",
          // 2A04
          "bigunion": "\u22C3",
          // 22C3
          "bigvee": "\u22C1",
          // 22C1
          "bigwedge": "\u22C0",
          // 22C0
          "binom": "\u249D",
          // 249D (UnicodeMath op)
          "binomial": "\u2467",
          // 2467 ((𝑎+𝑏)^𝑛=∑_(𝑘=0)^𝑛 𝑛⒞𝑘 𝑎^𝑘 𝑏^(𝑛−𝑘))
          "bmatrix": "\u24E2",
          // 24E2 (UnicodeMath op)
          "bot": "\u22A5",
          // 22A5
          "bowtie": "\u22C8",
          // 22C8
          "box": "\u25A1",
          // 25A1
          "boxdot": "\u22A1",
          // 22A1
          "boxed": "\u25AD",
          // 25AD
          "boxminus": "\u229F",
          // 229F
          "boxplus": "\u229E",
          // 229E
          "boxtimes": "\u22A0",
          // 22A0
          "bra": "\u27E8",
          // 27E8
          "breve": "\u0306",
          // 0306
          "bullet": "\u2219",
          // 2219
          "bumpeq": "\u224F",
          // 224F
          "by": "\xD7",
          // 00D7
          "cancel": "\u2571",
          // 2571
          "cap": "\u2229",
          // 2229
          "card": "\u24D2",
          // 24D2 (UnicodeMath op)
          "cases": "\u24B8",
          // 24B8 (UnicodeMath op)
          "cbrt": "\u221B",
          // 221B
          "ccwint": "\u2A11",
          // 2A11
          "cdot": "\u22C5",
          // 22C5
          "cdots": "\u22EF",
          // 22EF
          "cents": "\xA2",
          // 00A2
          "check": "\u030C",
          // 030C
          "chi": "\u03C7",
          // 03C7
          "choose": "\u249E",
          // 249E (UnicodeMath op)
          "circ": "\u2218",
          // 2218
          "circeq": "\u2257",
          // 2257
          "circle": "\u25EF",
          // 25EF
          "circlearrowleft": "\u21BA",
          // 21BA
          "circlearrowright": "\u21BB",
          // 21BB
          "circledast": "\u229B",
          // 229B
          "circledcirc": "\u229A",
          // 229A
          "circleddash": "\u229D",
          // 229D
          "circleddot": "\u2299",
          // 2299 (alias for xnor)
          "circledequal": "\u229C",
          // 229C
          "circledplus": "\u2295",
          // 2295 (alias for xor)
          "close": "\u2524",
          // 2524
          "clubsuit": "\u2663",
          // 2663
          "coint": "\u2232",
          // 2232
          "colon": "\u2236",
          // 2236
          "color": "\u270E",
          // 270E
          "comp": "\u2218",
          // 2218
          "complement": "\u2201",
          // 2201
          "cong": "\u2245",
          // 2245
          "contains": "\u220B",
          // 220B
          "contradiction": "\u22A5",
          // 22A5
          "coprod": "\u2210",
          // 2210
          "corr": "\u03C1",
          // 03C1
          "cross": "\u2A2F",
          // 2A2F
          "cup": "\u222A",
          // 222A
          "curlyeqprec": "\u22DE",
          // 22DE
          "curlyeqsucc": "\u22DF",
          // 22DF
          "curlyvee": "\u22CE",
          // 22CE
          "curlywedge": "\u22CF",
          // 22CF
          "curvearrowleft": "\u21B6",
          // 21B6
          "curvearrowright": "\u21B7",
          // 21B7
          "cwint": "\u2231",
          // 2231
          "dad": "\u0636",
          // 0636
          "dag": "\u2020",
          // 2020
          "dagger": "\u2020",
          // 2020
          "dal": "\u062F",
          // 062F
          "daleth": "\u2138",
          // 2138
          "dashleftarrow": "\u21E0",
          // 21E0
          "dashrightarrow": "\u21E2",
          // 21E2
          "dashv": "\u22A3",
          // 22A3
          "dd": "\u2146",
          // 2146
          "ddag": "\u2021",
          // 2021
          "ddagger": "\u2021",
          // 2021
          "ddddot": "\u20DC",
          // 20DC
          "dddot": "\u20DB",
          // 20DB
          "ddot": "\u0308",
          // 0308
          "ddots": "\u22F1",
          // 22F1
          "def": "\u24DC",
          // 24DC (UnicodeMath op)
          "defeq": "\u225D",
          // 225D
          "deg": "\xB0",
          // 00B0
          "degc": "\u2103",
          // 2103
          "degf": "\u2109",
          // 2109
          "degree": "\xB0",
          // 00B0
          "delta": "\u03B4",
          // 03B4
          "det": "\u24B1",
          // 24B1 (UnicodeMath op)
          "diamond": "\u22C4",
          // 22C4
          "diamondsuit": "\u2662",
          // 2662
          "directsum": "\u2295",
          // 2295
          "displaystyle": "\u24D3",
          // 24D3 (UnicodeMath op)
          "div": "\xF7",
          // 00F7
          "divide": "\u2223",
          // 2223
          "divideontimes": "\u22C7",
          // 22C7
          "dot": "\u0307",
          // 0307
          "doteq": "\u2250",
          // 2250
          "dotminus": "\u2238",
          // 2238
          "dotplus": "\u2214",
          // 2214
          "dots": "\u2026",
          // 2026
          "doubleH": "\u210D",
          // 210D
          "doubleint": "\u222C",
          // 222C
          "doubleprime": "\u2033",
          // 2033
          "downarrow": "\u2193",
          // 2193
          "downdownarrows": "\u21CA",
          // 21CA
          "downharpoonleft": "\u21C3",
          // 21C3
          "downharpoonright": "\u21C2",
          // 21C2
          "dprime": "\u2033",
          // 2033
          "dsmash": "\u2B07",
          // 2B07
          "ee": "\u2147",
          // 2147
          "eight": "8",
          // 0038
          "element": "\u2208",
          // 2208
          "ell": "\u2113",
          // 2113
          "ellipse": "\u2B2D",
          // 2B2D
          "emptyset": "\u2205",
          // 2205
          "emsp": "\u2003",
          // 2003
          "end": "\u3017",
          // 3017
          "endproof": "\u220E",
          // 220E
          "ensp": "\u2002",
          // 2002
          "entailment": "\u22A8",
          // 22A8
          "epar": "\u22D5",
          // 22D5
          "epsilon": "\u03F5",
          // 03F5
          "eqalign": "\u2588",
          // 2588
          "eqarray": "\u2588",
          // 2588
          "eqcirc": "\u2256",
          // 2256
          "eqgtr": "\u22DD",
          // 22DD
          "eqless": "\u22DC",
          // 22DC
          "eqno": "#",
          // 0023
          "equalparallel": "\u22D5",
          // 22D5
          "equiv": "\u2261",
          // 2261
          "eta": "\u03B7",
          // 03B7
          "eth": "\xF0",
          // 00F0
          "euler": "\u2107",
          // 2107
          "exists": "\u2203",
          // 2203
          "expect": "\u{1D53C}",
          // 1D53C
          "fallingdotseq": "\u2252",
          // 2252
          "false": "\u22A5",
          // 22A5
          "feh": "\u0641",
          // 0641
          "five": "5",
          // 0035
          "forall": "\u2200",
          // 2200
          "forces": "\u22A9",
          // 22A9
          "foreach": "\u2200",
          // 2200
          "forsome": "\u2203",
          // 2203
          "four": "4",
          // 0034
          "frac": "\u2341",
          // 2134
          "frakturH": "\u210C",
          // 210C
          "frown": "\u2322",
          // 2322
          "fullouterjoin": "\u27D7",
          // 27D7
          "funcapply": "\u2061",
          // 2061
          "gamma": "\u03B3",
          // 03B3
          "ge": "\u2265",
          // 2265
          "geq": "\u2265",
          // 2265
          "geqq": "\u2267",
          // 2267
          "gets": "\u2190",
          // 2190
          "gg": "\u226B",
          // 226B
          "ggg": "\u22D9",
          // 22D9
          "ghain": "\u063A",
          // 063A
          "gimel": "\u2137",
          // 2137
          "gneqq": "\u2269",
          // 2269
          "gnsim": "\u22E7",
          // 22E7
          "grad": "\u2207",
          // 2207
          "grave": "\u0300",
          // 0300
          "gtrdot": "\u22D7",
          // 22D7
          "gtreqless": "\u22DB",
          // 22DB
          "gtrless": "\u2277",
          // 2277
          "gtrsim": "\u2273",
          // 2273
          "hadamard": "\u2299",
          // 2299
          "hah": "\u062D",
          // 062D
          "hairsp": "\u200A",
          // 200A
          "half": "\xBD",
          // 00BD
          "hat": "\u0302",
          // 0302
          "hbar": "\u210F",
          // 210F
          "heartsuit": "\u2661",
          // 2661
          "heh": "\u0647",
          // 0647
          "hookleftarrow": "\u21A9",
          // 21A9
          "hookrightarrow": "\u21AA",
          // 21AA
          "hourglass": "\u23F3",
          // 23F3
          "hphantom": "\u2B04",
          // 2B04
          "hsmash": "\u2B0C",
          // 2B0C
          "hvec": "\u20D1",
          // 20D1
          "identity": "\u{1D408}",
          // 1D408
          "iff": "\u27FA",
          // 27FA
          "ii": "\u2148",
          // 2148
          "iiiint": "\u2A0C",
          // 2A0C
          "iiint": "\u222D",
          // 222D
          "iint": "\u222C",
          // 222C
          "imath": "\u0131",
          // 0131
          "implication": "\u2192",
          // 2192
          "implies": "\u2192",
          // 2192
          "in": "\u2208",
          // 2208
          "inc": "\u2206",
          // 2206
          "infinity": "\u221E",
          // 221E
          "infty": "\u221E",
          // 221E
          "int": "\u222B",
          // 222B
          "integral": "\u2466",
          // 2466 (1/2𝜋 ∫_0^2𝜋 ⅆ𝜃/(𝑎+𝑏 sin⁡𝜃)=1/√(𝑎²−𝑏²))
          "integralG": "\u246A",
          // 246A (∫_-∞^∞ 𝑒^-𝑥² ⅆ𝑥=√𝜋)
          "intent": "\u24D8",
          // 24D8 (UnicodeMath op)
          "intercal": "\u22BA",
          // 22BA
          "intersection": "\u2229",
          // 2229
          "iota": "\u03B9",
          // 03B9
          "iplus": "\u2064",
          // 2064
          "isep": "\u2063",
          // 2063
          "itimes": "\u2062",
          // 2062
          "jeem": "\u062C",
          // 062C
          "jj": "\u2149",
          // 2149
          "jmath": "\u0237",
          // 0237
          "join": "\u22C8",
          // 22C8
          "kaf": "\u0643",
          // 0643
          "kappa": "\u03BA",
          // 03BA
          "ket": "\u27E9",
          // 27E9
          "khah": "\u062E",
          // 062E
          "kron": "\u2297",
          // 2297
          "labove": "\u2514",
          // 2514
          "lam": "\u0644",
          // 0644
          "lambda": "\u03BB",
          // 03BB
          "land": "\u2227",
          // 2227
          "langle": "\u27E8",
          // 27E8
          "laplace": "\u2206",
          // 2206
          "lbbrack": "\u27E6",
          // 27E6
          "lbelow": "\u250C",
          // 250C
          "lbrace": "{",
          // 007B
          "lbrack": "[",
          // 005B
          "lceil": "\u2308",
          // 2308
          "ldiv": "\u2215",
          // 2215
          "ldivide": "\u2215",
          // 2215
          "ldots": "\u2026",
          // 2026
          "ldsh": "\u21B2",
          // 21B2
          "le": "\u2264",
          // 2264
          "left": "\u251C",
          // 251C
          "leftarrow": "\u2190",
          // 2190
          "leftarrowtail": "\u21A2",
          // 21A2
          "leftharpoondown": "\u21BD",
          // 21BD
          "leftharpoonup": "\u21BC",
          // 21BC
          "leftleftarrows": "\u21C7",
          // 21C7
          "leftouterjoin": "\u27D5",
          // 27D5
          "leftrightarrow": "\u2194",
          // 2194
          "leftrightarrows": "\u21C6",
          // 21C6
          "leftrightharpoons": "\u21CB",
          // 21CB
          "leftrightwavearrow": "\u21AD",
          // 21AD
          "leftsquigarrow": "\u21DC",
          // 21DC
          "leftthreetimes": "\u22CB",
          // 22CB
          "leftwavearrow": "\u219C",
          // 219C
          "leq": "\u2264",
          // 2264
          "leqq": "\u2266",
          // 2266
          "lessdot": "\u22D6",
          // 22D6
          "lesseqgtr": "\u22DA",
          // 22DA
          "lessgtr": "\u2276",
          // 2276
          "lesssim": "\u2272",
          // 2272
          "lfloor": "\u230A",
          // 230A
          "lhvec": "\u20D0",
          // 20D0
          "limit": "\u246B",
          // 246B (lim_(𝑛→∞) (1+1/𝑛)^𝑛=𝑒)
          "ll": "\u226A",
          // 226A
          "lll": "\u22D8",
          // 22D8
          "lmoust": "\u23B0",
          // 23B0
          "lneqq": "\u2268",
          // 2268
          "lnot": "\xAC",
          // 00AC
          "lnsim": "\u22E6",
          // 22E6
          "longdiv": "\u27CC",
          // 27CC
          "longleftarrow": "\u27F5",
          // 27F5
          "longleftrightarrow": "\u27F7",
          // 27F7
          "longmapsto": "\u27FC",
          // 27FC
          "longmapstoleft": "\u27FB",
          // 27FB
          "longrightarrow": "\u27F6",
          // 27F6
          "looparrowleft": "\u21AB",
          // 21AB
          "looparrowright": "\u21AC",
          // 21AC
          "lor": "\u2228",
          // 2228
          "lparen": "(",
          // 0028
          "lrhar": "\u21CB",
          // 21CB
          "ltimes": "\u22C9",
          // 22C9
          "lvec": "\u20D6",
          // 20D6
          "lvert": "|",
          // 007C
          "mapsto": "\u21A6",
          // 21A6
          "mapstoleft": "\u21A4",
          // 21A4
          "mathparagraph": "\xB6",
          // 00B6
          "matrix": "\u25A0",
          // 25A0
          "md": "\u2357",
          // 2357 (use to start markdown)
          "mean": "\u03BC",
          // 03BC
          "measangle": "\u2221",
          // 2221
          "medsp": "\u205F",
          // 205F
          "meem": "\u0645",
          // 0645
          "meq": "\u225E",
          // 225E
          "mid": "\u2223",
          // 2223
          "models": "\u22A8",
          // 22A8
          "mp": "\u2213",
          // 2213
          "mu": "\u03BC",
          // 03BC
          "multimap": "\u22B8",
          // 22B8
          "owns": "\u220B",
          // 220B
          "nLeftarrow": "\u21CD",
          // 21CD
          "nLeftrightarrow": "\u21CE",
          // 21CE
          "nRightarrow": "\u21CF",
          // 21CF
          "nVDash": "\u22AF",
          // 22AF
          "nVdash": "\u22AE",
          // 22AE
          "nabla": "\u2207",
          // 2207
          "nand": "\u22BC",
          // 22BC
          "napprox": "\u2249",
          // 2249
          "naryand": "\u2592",
          // 2592
          "nasymp": "\u226D",
          // 226D
          "nbsp": "\xA0",
          // 00A0
          "ncong": "\u2247",
          // 2247
          "ndiv": "\u2298",
          // 2298
          "ne": "\u2260",
          // 2260
          "nearrow": "\u2197",
          // 2197
          "neg": "\xAC",
          // 00AC
          "neq": "\u2260",
          // 2260
          "nequiv": "\u2262",
          // 2262
          "nexists": "\u2204",
          // 2204
          "newcommand": "\u24DC",
          // 24DC (UnicodeMath op)
          "ngeq": "\u2271",
          // 2271
          "ngt": "\u226F",
          // 226F
          "ni": "\u220B",
          // 220B
          "nine": "9",
          // 0039
          "nleftarrow": "\u219A",
          // 219A
          "nleftrightarrow": "\u21AE",
          // 21AE
          "nleq": "\u2270",
          // 2270
          "nless": "\u226E",
          // 226E
          "nlt": "\u226E",
          // 226E
          "nmid": "\u2224",
          // 2224
          "nodotbeh": "\u066E",
          // 066E
          "nodotqaf": "\u066F",
          // 066F
          "nodotfeh": "\u06A1",
          // 06A1
          "nodotnoon": "\u06BA",
          // 06BA
          "noon": "\u0646",
          // 0646
          "nor": "\u22BD",
          // 22BD
          "norm": "\u2016",
          // 2016
          "not": "/",
          // 002F
          "notapprox": "\u2249",
          // 2249
          "notcong": "\u2247",
          // 2247
          "notdivide": "\u2224",
          // 2224
          "notgeq": "\u2271",
          // 2271
          "notgt": "\u226F",
          // 226F
          "notin": "\u2209",
          // 2209
          "notleq": "\u2270",
          // 2270
          "notlt": "\u226E",
          // 226E
          "notni": "\u220C",
          // 220C
          "notsubset": "\u2284",
          // 2284
          "notsubseteq": "\u2288",
          // 2288
          "notsuperset": "\u2285",
          // 2285
          "notsuperseteq": "\u2289",
          // 2289
          "nparallel": "\u2226",
          // 2226
          "nprec": "\u2280",
          // 2280
          "npreccurlyeq": "\u22E0",
          // 22E0
          "nrightarrow": "\u219B",
          // 219B
          "nsim": "\u2241",
          // 2241
          "nsimeq": "\u2244",
          // 2244
          "nsqsubseteq": "\u22E2",
          // 22E2
          "nsqsupseteq": "\u22E3",
          // 22E3
          "nsub": "\u2284",
          // 2284
          "nsubseteq": "\u2288",
          // 2288
          "nsucc": "\u2281",
          // 2281
          "nsucccurlyeq": "\u22E1",
          // 22E1
          "nsup": "\u2285",
          // 2285
          "nsupseteq": "\u2289",
          // 2289
          "ntriangleleft": "\u22EA",
          // 22EA
          "ntrianglelefteq": "\u22EC",
          // 22EC
          "ntriangleright": "\u22EB",
          // 22EB
          "ntrianglerighteq": "\u22ED",
          // 22ED
          "nu": "\u03BD",
          // 03BD
          "numsp": "\u2007",
          // 2007
          "nvDash": "\u22AD",
          // 22AD
          "nvdash": "\u22AC",
          // 22AC
          "nwarrow": "\u2196",
          // 2196
          "oast": "\u229B",
          // 229B
          "ocirc": "\u229A",
          // 229A
          "odash": "\u229D",
          // 229D
          "odot": "\u2299",
          // 2299
          "oeq": "\u229C",
          // 229C
          "of": "\u2592",
          // 2592 (UnicodeMath op)
          "oiiint": "\u2230",
          // 2230
          "oiint": "\u222F",
          // 222F
          "oint": "\u222E",
          // 222E
          "omega": "\u03C9",
          // 03C9
          "ominus": "\u2296",
          // 2296
          "one": "1",
          // 0031
          "oo": "\u221E",
          // 221E
          "open": "\u251C",
          // 251C
          "oplus": "\u2295",
          // 2295
          "or": "\u2228",
          // 2228
          "oslash": "\u2298",
          // 2298
          "otimes": "\u2297",
          // 2297
          "over": "/",
          // 002F
          "overbar": "\xAF",
          // 00AF
          "overbrace": "\u23DE",
          // 23DE
          "overbracket": "\u23B4",
          // 23B4
          "overline": "\xAF",
          // 00AF
          "overparen": "\u23DC",
          // 23DC
          "overshell": "\u23E0",
          // 23E0
          "parallel": "\u2225",
          // 2225
          "parallelogram": "\u25B1",
          // 25B1
          "partial": "\u2202",
          // 2202
          "perp": "\u22A5",
          // 22A5
          "phantom": "\u27E1",
          // 27E1
          "phi": "\u03D5",
          // 03D5
          "pi": "\u03C0",
          // 03C0
          "pitchfork": "\u22D4",
          // 22D4
          "planck": "\u210F",
          // 210F (alias for hbar)
          "plasma": "\u247F",
          // 247F (𝑍(𝛾+𝑖𝜔−𝑖𝜈)=𝑖/√𝜋 ∫_−∞^∞ 𝑒^(−(𝜔−𝜔′)^2 \/(Δ𝜔)^2)/(𝛾+𝑖(𝜔′−𝜈)) ⅆ𝜔′)
          "pm": "\xB1",
          // 00B1
          "pmatrix": "\u24A8",
          // 24A8 (UnicodeMath op)
          "powerset": "\u2118",
          // 2118
          "pppprime": "\u2057",
          // 2057
          "ppprime": "\u2034",
          // 2034
          "pprime": "\u2033",
          // 2033
          "prcue": "\u227C",
          // 227C
          "prec": "\u227A",
          // 227A
          "preccurlyeq": "\u227C",
          // 227C
          "preceq": "\u2AAF",
          // 2AAF
          "precneq": "\u2AB1",
          // 2AB1
          "precnsim": "\u22E8",
          // 22E8
          "precsim": "\u227E",
          // 227E
          "prime": "\u2032",
          // 2032
          "prob": "\u2119",
          // 2119
          "prod": "\u220F",
          // 220F
          "propto": "\u221D",
          // 221D
          "proves": "\u22A2",
          // 22A2
          "psi": "\u03C8",
          // 03C8
          "qaf": "\u0642",
          // 0642
          "qdrt": "\u221C",
          // 221C
          "qed": "\u220E",
          // 220E
          "qprime": "\u2057",
          // 2057
          "quad": "\u2003",
          // 2003
          "quadprime": "\u2057",
          // 2057
          "quadratic": "\u2469",
          // 24d9 (𝑥=(−𝑏±√(𝑏²−4𝑎𝑐))/2𝑎)
          "quarter": "\xBC",
          // 00BC
          "rad": "\u33AD",
          // 33AD
          "rangle": "\u27E9",
          // 27E9
          "ratio": "\u2236",
          // 2236
          "ray": "\u20D7",
          // 20D7
          "rbbrack": "\u27E7",
          // 27E7
          "rbelow": "\u2510",
          // 2510
          "rbrace": "}",
          // 007D
          "rbrack": "]",
          // 005D
          "rceil": "\u2309",
          // 2309
          "rddots": "\u22F0",
          // 22F0
          "rect": "\u25AD",
          // 25AD
          "reh": "\u0631",
          // 0631
          "relax": "\u24DD",
          // 24DD (UnicodeMath op)
          "repeat": "\xAF",
          // 00AF
          "repeating": "\xAF",
          // 00AF
          "revpilcrow": "\u204B",
          // 204B
          "rfloor": "\u230B",
          // 230B
          "rho": "\u03C1",
          // 03C1
          "rhvec": "\u20D1",
          // 20D1
          "right": "\u2524",
          // 2524
          "rightangle": "\u221F",
          // 221F
          "rightarrow": "\u2192",
          // 2192
          "rightarrowtail": "\u21A3",
          // 21A3
          "rightharpoondown": "\u21C1",
          // 21C1
          "rightharpoonup": "\u21C0",
          // 21C0
          "rightleftarrows": "\u21C4",
          // 21C4
          "rightleftharpoons": "\u21CC",
          // 21CC
          "rightouterjoin": "\u27D6",
          // 27D6
          "rightrightarrows": "\u21C9",
          // 21C9
          "rightthreetimes": "\u22CC",
          // 22CC
          "righttriangle": "\u22BF",
          // 22BF
          "rightwavearrow": "\u219D",
          // 219D
          "risingdotseq": "\u2253",
          // 2253
          "rlhar": "\u21CC",
          // 21CC
          "rmoust": "\u23B1",
          // 23B1
          "root": "\u24AD",
          // 24AD (UnicodeMath op)
          "rparen": ")",
          // 0029
          "rrect": "\u25A2",
          // 25A2
          "rtimes": "\u22CA",
          // 22CA
          "rtriangle": "\u22BF",
          // 22BF
          "rvert": "|",
          // 007C
          "sad": "\u0635",
          // 0635
          "sdiv": "\u2044",
          // 2044
          "sdivide": "\u2044",
          // 2044
          "searrow": "\u2198",
          // 2198
          "seen": "\u0633",
          // 0633
          "setminus": "\u2216",
          // 2216
          "seven": "7",
          // 0037
          "sheen": "\u0634",
          // 0634
          "sigma": "\u03C3",
          // 03C3
          "sim": "\u223C",
          // 223C
          "simeq": "\u2243",
          // 2243
          "six": "6",
          // 0036
          "smash": "\u2B0D",
          // 2B0D
          "smile": "\u2323",
          // 2323
          "spadesuit": "\u2660",
          // 2660
          "sqcap": "\u2293",
          // 2293
          "sqcup": "\u2294",
          // 2294
          "sqrt": "\u221A",
          // 221A
          "sqsubset": "\u228F",
          // 228F
          "sqsubseteq": "\u2291",
          // 2291
          "sqsupset": "\u2290",
          // 2290
          "sqsupseteq": "\u2292",
          // 2292
          "star": "\u22C6",
          // 22C6
          "stddev": "\u03C3",
          // 03C3
          "subset": "\u2282",
          // 2282
          "subseteq": "\u2286",
          // 2286
          "subsetneq": "\u228A",
          // 228A
          "subsetnoteq": "\u228A",
          // 228A
          "subsub": "\u2AD5",
          // 2AD5
          "subsup": "\u2AD3",
          // 2AD3
          "succ": "\u227B",
          // 227B
          "succcurlyeq": "\u227D",
          // 227D
          "succeq": "\u227D",
          // 227D
          "succnsim": "\u22E9",
          // 22E9
          "succsim": "\u227F",
          // 227F
          "sum": "\u2211",
          // 2211
          "supset": "\u2283",
          // 2283
          "supseteq": "\u2287",
          // 2287
          "supsetneq": "\u228B",
          // 228B
          "supsetnoteq": "\u228B",
          // 228B
          "supsub": "\u2AD4",
          // 2AD4
          "supsup": "\u2AD6",
          // 2AD6
          "surd": "\u221A",
          // 221A
          "swarrow": "\u2199",
          // 2199
          "tah": "\u0637",
          // 0637
          "tau": "\u03C4",
          // 03C4
          "tautology": "\u22A4",
          // 22A4
          "thal": "\u0630",
          // 0630
          "teh": "\u062A",
          // 062A
          "text": "\u24E3",
          // 24E3 (UnicodeMath op)
          "textrm": "\u24E3",
          // 24E3 (UnicodeMath op)
          "theh": "\u062B",
          // 062B
          "theta": "\u03B8",
          // 03B8
          "thicksp": "\u2005",
          // 2005
          "thinsp": "\u2009",
          // 2009
          "third": "\u2153",
          // 2153
          "three": "3",
          // 0033
          "tilde": "\u0303",
          // 0303
          "times": "\xD7",
          // 00D7
          "to": "\u2192",
          // 2192
          "top": "\u22A4",
          // 22A4
          "tprime": "\u2034",
          // 2034
          "triangle": "\u25B3",
          // 25B3
          "triangleleft": "\u25C1",
          // 25C1
          "trianglelefteq": "\u22B4",
          // 22B4
          "triangleminus": "\u2A3A",
          // 2A3A
          "triangleplus": "\u2A39",
          // 2A39
          "triangleright": "\u25B7",
          // 25B7
          "trianglerighteq": "\u22B5",
          // 22B5
          "triangletimes": "\u2A3B",
          // 2A3B
          "tripleint": "\u222D",
          // 222D
          "tripleprime": "\u2034",
          // 2034
          "true": "\u22A8",
          // 22A8
          "turnedF": "\u2132",
          // 2132
          "turnediota": "\u2129",
          // 2129
          "tvec": "\u20E1",
          // 20E1
          "two": "2",
          // 0032
          "twoheadleftarrow": "\u219E",
          // 219E
          "twoheadrightarrow": "\u21A0",
          // 21A0
          "ubar": "\u0332",
          // 0332
          "underbar": "\u2581",
          // 2581
          "underbrace": "\u23DF",
          // 23DF
          "underbracket": "\u23B5",
          // 23B5
          "underline": "\u2581",
          // 2581
          "underparen": "\u23DD",
          // 23DD
          "undershell": "\u23E1",
          // 23E1
          "union": "\u222A",
          // 222A
          "uparrow": "\u2191",
          // 2191
          "updownarrow": "\u2195",
          // 2195
          "updownarrows": "\u21C5",
          // 21C5
          "upharpoonleft": "\u21BF",
          // 21BF
          "upharpoonright": "\u21BE",
          // 21BE
          "uplus": "\u228E",
          // 228E
          "upsilon": "\u03C5",
          // 03C5
          "upuparrows": "\u21C8",
          // 21C8
          "varepsilon": "\u03B5",
          // 03B5
          "varkappa": "\u03F0",
          // 03F0
          "varphi": "\u03C6",
          // 03C6
          "varpi": "\u03D6",
          // 03D6
          "varrho": "\u03F1",
          // 03F1
          "varsigma": "\u03C2",
          // 03C2
          "vartheta": "\u03D1",
          // 03D1
          "vartriangleleft": "\u22B2",
          // 22B2
          "vartriangleright": "\u22B3",
          // 22B3
          "vbar": "\u2502",
          // 2502
          "vdash": "\u22A2",
          // 22A2
          "vdots": "\u22EE",
          // 22EE
          "vec": "\u20D7",
          // 20D7
          "vectimes": "\u2A2F",
          // 2A2F
          "vee": "\u2228",
          // 2228
          "vert": "|",
          // 007C
          "vinculum": "\xAF",
          // 00AF
          "vmatrix": "\u24B1",
          // 24B1 (UnicodeMath op)
          "vphantom": "\u21F3",
          // 21F3
          "vthicksp": "\u2004",
          // 2004
          "waveeq": "\u2473",
          // 2473 (𝑖ℏ 𝜕𝜓(𝑥,𝑡)/𝜕𝑡 =[−ℏ²/2𝑚 𝜕²/𝜕𝑥²+𝑉(𝑥,𝑡)]𝜓(𝑥,𝑡))
          "waw": "\u0648",
          // 0648
          "wedge": "\u2227",
          // 2227
          "widehat": "\u0302",
          // 0302
          "widetilde": "\u0303",
          // 0303
          "wp": "\u2118",
          // 2118
          "wr": "\u2240",
          // 2240
          "xcancel": "\u2573",
          // 2573
          "xi": "\u03BE",
          // 03BE
          "xnor": "\u2299",
          // 2299
          "xor": "\u2295",
          // 2295
          "yeh": "\u064A",
          // 064A
          "zah": "\u0638",
          // 0638
          "zain": "\u0632",
          // 0632
          "zero": "0",
          // 0030
          "zeta": "\u03B6",
          // 03B6
          "zwnj": "\u200C",
          // 200C
          "zwsp": "\u200B"
          // 200B
        };
        function resolveCW(unicodemath) {
          let cwPrev = "";
          let res = unicodemath.replace(/\\([A-Za-z0-9]+) ?/g, (match, cw) => {
            if (cwPrev == "def" || cwPrev == "newcommand") {
              cwPrev = "";
              return match;
            }
            cwPrev = cw;
            if (isFunctionName(cw))
              return " " + cw;
            if (cw.startsWith("u") && cw.length >= 5) {
              try {
                let symbol2 = String.fromCodePoint("0x" + cw.substring(1));
                return symbol2;
              } catch (e) {
              }
            }
            let cch = cw.length;
            if (cch > 3) {
              let mathStyle = "";
              let c2 = "";
              if (cw.startsWith("Bbb") || cw.startsWith("double")) {
                mathStyle = "Bbb";
                cw = mathStyle + cw[cw.length - 1];
              } else if (cw.startsWith("script")) {
                mathStyle = "mscr";
                cw = mathStyle + cw[cw.length - 1];
              } else if (cw.startsWith("bold")) {
                mathStyle = "mbf";
                cw = mathStyle + cw.substring(4);
              } else if (cw[0] == "m") {
                for (let i = 0; i < mathStyles.length; i++) {
                  if (cw.startsWith(mathStyles[i])) {
                    mathStyle = mathStyles[i];
                    break;
                  }
                }
              }
              if (mathStyle) {
                c2 = cw.substring(mathStyle.length);
                if (c2 != void 0 && c2.length) {
                  if (c2.length > 1) {
                    c2 = controlWords[c2];
                  }
                  if (c2 != void 0) {
                    if (mathStyle == "mup") {
                      return '"' + c2 + '"';
                    }
                    if (mathStyle == "mitBbb") {
                      const mitBbb = { "D": "\u2145", "d": "\u2146", "e": "\u2147", "i": "\u2148", "j": "\u2149" };
                      return mitBbb[c2];
                    }
                    return getMathAlphanumeric(c2, mathStyle);
                  }
                }
              }
            }
            let symbol = controlWords[cw];
            if (symbol != void 0) {
              if (!inRange("\u2460", symbol, "\u2487"))
                return symbol;
              let x = document.getElementById("Examples");
              if (x && x.childNodes[0]) {
                let iEx = symbol.codePointAt(0) - 9312;
                x = x.childNodes[0];
                symbol = x.childNodes[iEx].innerText;
                return symbol;
              }
            }
            if (cw.length == 6 && cw.startsWith("frac") && isAsciiDigit(cw[4]) && isAsciiDigit(cw[5])) {
              return getUnicodeFraction(cw[4], cw[5]);
            }
            return '"' + match + '"';
          });
          return res;
        }
        if (ummlConfig && ummlConfig.customControlWords) {
          Object.entries(ummlConfig.customControlWords).forEach(([cw, body]) => {
            controlWords[cw] = body;
          });
        }
        var keys = Object.keys(controlWords);
        function getPartialMatches(cw) {
          let cKeys = keys.length;
          let iMax = cKeys - 1;
          let iMid;
          let iMin = 0;
          let key;
          let matches = [];
          do {
            iMid = Math.floor((iMin + iMax) / 2);
            key = keys[iMid];
            if (key.startsWith(cw)) {
              matches.push(key + " " + controlWords[key]);
              break;
            }
            if (cw < key)
              iMax = iMid - 1;
            else
              iMin = iMid + 1;
          } while (iMin <= iMax);
          if (matches.length) {
            for (let j = iMid - 1; j >= 0; j--) {
              key = keys[j];
              if (!key.startsWith(cw))
                break;
              matches.unshift(key + " " + controlWords[key]);
            }
            for (let j = iMid + 1; j < cKeys; j++) {
              key = keys[j];
              if (!key.startsWith(cw))
                break;
              matches.push(key + " " + controlWords[key]);
            }
          }
          return matches;
        }
        function binarySearchInsert(arr, target) {
          let left = 0;
          let right = arr.length - 1;
          while (left <= right) {
            const mid = Math.floor((left + right) / 2);
            if (arr[mid] === target) {
              arr[mid] = target;
              return mid;
            }
            if (arr[mid] < target)
              left = mid + 1;
            else
              right = mid - 1;
          }
          arr.splice(left, 0, target);
          return left;
        }
        function isFunctionName(fn) {
          if (!fn.length)
            return false;
          if (fn.length >= 4 && fn[0] == "a") {
            let i = fn.substring(1, 3) == "rc" ? 3 : 1;
            fn = fn.substring(i);
          }
          if (fn.length == 4 && fn[3] == "h")
            fn = fn.substring(0, 3);
          return [
            "Im",
            "Pr",
            "Re",
            "arg",
            "cos",
            "cot",
            "csc",
            "ctg",
            "deg",
            "det",
            "dim",
            "erf",
            "exp",
            "gcd",
            "hom",
            "inf",
            "ker",
            "lim",
            "log",
            "ln",
            "max",
            "min",
            "mod",
            "sec",
            "sin",
            "sup",
            "tan",
            "tg"
          ].includes(fn);
        }
        function foldMathItalics(chars) {
          let fn = "";
          let code;
          for (let i = 0; i < chars.length; i += code > 65535 ? 2 : 1) {
            let ch = chars[i];
            code = chars.codePointAt(i);
            if (code >= 8450) {
              ch = foldMathItalic(code);
            }
            fn += ch;
          }
          return fn;
        }
        function italicizeCharacter(c2) {
          return c2 < "\u0391" || c2 > "\u03A9" && c2 != "\u2207" ? getMathAlphanumeric(c2, "mit") : c2;
        }
        function italicizeCharacters(chars) {
          return Array.from(chars).map((c2) => {
            return c2 < "\u0391" || c2 > "\u03A9" && c2 != "\u2207" ? getMathAlphanumeric(c2, "mit") : c2;
          }).join("");
        }
        function getAbsArg(content) {
          if (Array.isArray(content) && content[0].atoms && content[0].atoms.length == 1 && content[0].atoms[0].chars) {
            let arg = content[0].atoms[0].chars;
            let ch = getCh(arg, 0);
            if (ch.length == arg.length)
              return ch;
          }
          return "$a";
        }
        function getIntervalArg(content, n) {
          if (!Array.isArray(content) || n != 0 && n != 2)
            return "";
          let arg = content[n];
          if (Array.isArray(arg))
            arg = arg.flat().join("");
          let ch = getCh(arg, 0);
          if (arg.length > ch.length && !isAsciiDigit(arg[0]) && !"-\u2212+\u221E".includes(arg[0]))
            arg = "$" + (n ? "b" : "a");
          return arg;
        }
        function getIntervalEndPoint(arg, content) {
          if (arg[0] == "$") {
            let ret = { atoms: [{ chars: content.flat().join("") }] };
            ret.atoms.arg = arg.substring(1);
            return ret;
          }
          return isAsciiDigit(arg[0]) ? { number: arg } : { atoms: [{ chars: arg }] };
        }
        function getOrder(high) {
          if (high.expr)
            return high.expr[0][0].number;
          if (high.atoms)
            return high.atoms[0].chars;
          if (Array.isArray(high)) {
            if (high[0].number)
              return high[0].number;
            if (high[0].operator)
              return "";
            if (high[0].atoms)
              return high[0].atoms[0].chars;
          }
          return "$n";
        }
        function getScriptArg(dsty, value) {
          let arg = value.arg;
          let intent = value.intent;
          if (!arg && Array.isArray(value) && value[0].bracketed)
            arg = value[0].bracketed.arg;
          if (!arg && !intent)
            return mtransform(dsty, dropOutermostParens(value));
          value = dropOutermostParens(value);
          if (Array.isArray(value) && value[0].expr) {
            if (arg)
              value[0].expr.arg = arg;
            if (intent)
              value[0].expr.intent = intent;
          } else {
            if (arg)
              value.arg = arg;
            if (intent)
              value.intent = intent;
          }
          return mtransform(dsty, value);
        }
        function getScript(limit, ref) {
          if (limit == void 0)
            return "";
          if (!Array.isArray(limit)) {
            if (!limit.expr || !Array.isArray(limit.expr))
              return "";
            limit = limit.expr[0];
          }
          if (limit.length > 1)
            return ref;
          limit = limit[0];
          if (limit.atoms) {
            if (limit.atoms.chars)
              return limit.atoms.chars;
            if (Array.isArray(limit.atoms) && limit.atoms[0].chars)
              return limit.atoms[0].chars;
          }
          if (limit.number) {
            return limit.number;
          }
          return ref;
        }
        function getVariable(arg) {
          if (!Array.isArray(arg) || !arg[0].atoms || arg[0].atoms.length > 1 || !arg[0].atoms[0].chars) {
            return "$";
          }
          let ch = getCh(arg[0].atoms[0].chars, 0);
          return ch.length == arg[0].atoms[0].chars.length ? ch : "$";
        }
        function getDifferentialInfo(of, n) {
          let arg = of[n];
          let darg = "";
          let order = "1";
          let script = false;
          let arg1;
          if (n != 0 && n != 1 || !Array.isArray(arg))
            return [0, 0, 0];
          arg = arg[0];
          if (arg == void 0)
            return [0, 0, 0];
          if (arg.expr) {
            arg = arg.expr;
            if (Array.isArray(arg))
              arg = arg[0];
            if (Array.isArray(arg)) {
              if (arg.length > 1)
                arg1 = arg[1];
              arg = arg[0];
            }
          }
          if (arg.function) {
            arg = arg.function.f;
            if (n == 1 && arg.atoms && arg.atoms.chars) {
              let chars = arg.atoms.chars;
              let chD2 = getCh(chars, 0);
              let iOff = chD2.length;
              if (!"d\u2146\u2202\u{1D451}\u{1D715}".includes(chD2))
                return [0, 0, 0];
              if (chars[iOff] == ",")
                iOff++;
              return [chD2, order, chars.substring(iOff)];
            }
          }
          let chD = getChD(arg);
          if (!chD)
            return [0, 0, 0];
          let cchChD = chD.length;
          if (arg.script) {
            if (arg.script.high) {
              order = getOrder(arg.script.high);
              if (!arg1 && !order) {
                order = "1";
                darg = "$f";
              }
            }
            arg = arg.script.base;
            script = true;
          }
          if (n == 1) {
            if (script) {
              let chars = getChars(arg);
              darg = chars.substring(cchChD);
            } else {
              let primes = 0;
              if (arg.primed) {
                primes = arg.primed.primes;
                arg = arg.primed.base;
              }
              let cch = arg.atoms[0].chars.length;
              let chD1 = chD;
              let k2 = 1;
              darg = [];
              for (let i = cchChD; cch > i && chD1 == chD; k2++) {
                let chWrt = getCh(arg.atoms[0].chars, i);
                if (primes && i + chWrt.length >= cch)
                  chWrt += processPrimes(primes);
                darg.push(chWrt);
                i += chWrt.length;
                if (cch <= i)
                  break;
                chD1 = getCh(arg.atoms[0].chars, i);
                i += cchChD;
              }
              order = k2.toString();
            }
          } else {
            if (script) {
              if (!arg1 && of[0].length > 1)
                arg1 = of[0][1];
              if (arg1) {
                if (arg1.script || arg1.primed || arg1.function || of[0].length > 2) {
                  darg = "$f";
                } else if (arg1.atoms) {
                  darg = getCh(arg1.atoms[0].chars, 0);
                }
              }
            } else if (of[0].length > 0 && arg.atoms) {
              arg = arg.atoms;
              if (Array.isArray(arg))
                arg = arg[0];
              if (arg.chars.length == cchChD) {
                if (of[0].length > 1 && of[0][1].bracketed) {
                  of[0][1].bracketed.arg = "f";
                  darg = "$f";
                }
              } else if (arg.funct) {
                darg = "$f";
              } else {
                if (arg.chars[cchChD] == ",")
                  cchChD++;
                darg = getCh(arg.chars, cchChD);
                if (of[0].length > 1) {
                  darg = "$f";
                }
              }
            } else if (arg.primed) {
              darg = "$f";
            }
          }
          return [chD, order, darg];
        }
        const astralPrivateMap = [
          // dummy entry
          { astral: { begin: 0, end: 0 }, private: { begin: 0, end: 0 } },
          // Mathematical Alphanumeric Symbols
          { astral: { begin: 119808, end: 120831 }, private: { begin: 57344, end: 58367 } },
          // emoji (generated by ../utils/emoji.py)
          { astral: { begin: 126980, end: 126980 }, private: { begin: 58368, end: 58368 } },
          { astral: { begin: 127183, end: 127183 }, private: { begin: 58369, end: 58369 } },
          { astral: { begin: 127374, end: 127374 }, private: { begin: 58370, end: 58370 } },
          { astral: { begin: 127377, end: 127386 }, private: { begin: 58371, end: 58380 } },
          { astral: { begin: 127462, end: 127487 }, private: { begin: 58381, end: 58406 } },
          { astral: { begin: 127489, end: 127489 }, private: { begin: 58407, end: 58407 } },
          { astral: { begin: 127514, end: 127514 }, private: { begin: 58408, end: 58408 } },
          { astral: { begin: 127535, end: 127535 }, private: { begin: 58409, end: 58409 } },
          { astral: { begin: 127538, end: 127542 }, private: { begin: 58410, end: 58414 } },
          { astral: { begin: 127544, end: 127546 }, private: { begin: 58415, end: 58417 } },
          { astral: { begin: 127568, end: 127569 }, private: { begin: 58418, end: 58419 } },
          { astral: { begin: 127744, end: 127776 }, private: { begin: 58420, end: 58452 } },
          { astral: { begin: 127789, end: 127797 }, private: { begin: 58453, end: 58461 } },
          { astral: { begin: 127799, end: 127868 }, private: { begin: 58462, end: 58531 } },
          { astral: { begin: 127870, end: 127891 }, private: { begin: 58532, end: 58553 } },
          { astral: { begin: 127904, end: 127946 }, private: { begin: 58554, end: 58596 } },
          { astral: { begin: 127951, end: 127955 }, private: { begin: 58597, end: 58601 } },
          { astral: { begin: 127968, end: 127984 }, private: { begin: 58602, end: 58618 } },
          { astral: { begin: 127988, end: 127988 }, private: { begin: 58619, end: 58619 } },
          { astral: { begin: 127992, end: 128062 }, private: { begin: 58620, end: 58690 } },
          { astral: { begin: 128064, end: 128064 }, private: { begin: 58691, end: 58691 } },
          { astral: { begin: 128066, end: 128252 }, private: { begin: 58692, end: 58878 } },
          { astral: { begin: 128255, end: 128317 }, private: { begin: 58879, end: 58941 } },
          { astral: { begin: 128331, end: 128334 }, private: { begin: 58942, end: 58945 } },
          { astral: { begin: 128336, end: 128359 }, private: { begin: 58946, end: 58969 } },
          { astral: { begin: 128378, end: 128378 }, private: { begin: 58970, end: 58970 } },
          { astral: { begin: 128405, end: 128406 }, private: { begin: 58971, end: 58972 } },
          { astral: { begin: 128420, end: 128420 }, private: { begin: 58973, end: 58973 } },
          { astral: { begin: 128507, end: 128591 }, private: { begin: 58974, end: 59058 } },
          { astral: { begin: 128640, end: 128709 }, private: { begin: 59059, end: 59128 } },
          { astral: { begin: 128716, end: 128716 }, private: { begin: 59129, end: 59129 } },
          { astral: { begin: 128720, end: 128722 }, private: { begin: 59130, end: 59132 } },
          { astral: { begin: 128725, end: 128725 }, private: { begin: 59133, end: 59133 } },
          { astral: { begin: 128747, end: 128748 }, private: { begin: 59134, end: 59135 } },
          { astral: { begin: 128756, end: 128762 }, private: { begin: 59136, end: 59142 } },
          { astral: { begin: 128992, end: 129003 }, private: { begin: 59143, end: 59154 } },
          { astral: { begin: 129293, end: 129338 }, private: { begin: 59155, end: 59200 } },
          { astral: { begin: 129340, end: 129349 }, private: { begin: 59201, end: 59210 } },
          { astral: { begin: 129351, end: 129393 }, private: { begin: 59211, end: 59253 } },
          { astral: { begin: 129395, end: 129398 }, private: { begin: 59254, end: 59257 } },
          { astral: { begin: 129402, end: 129442 }, private: { begin: 59258, end: 59298 } },
          { astral: { begin: 129445, end: 129450 }, private: { begin: 59299, end: 59304 } },
          { astral: { begin: 129454, end: 129482 }, private: { begin: 59305, end: 59333 } },
          { astral: { begin: 129485, end: 129535 }, private: { begin: 59334, end: 59384 } },
          { astral: { begin: 129648, end: 129651 }, private: { begin: 59385, end: 59388 } },
          { astral: { begin: 129656, end: 129658 }, private: { begin: 59389, end: 59391 } },
          { astral: { begin: 129664, end: 129666 }, private: { begin: 59392, end: 59394 } },
          { astral: { begin: 129680, end: 129685 }, private: { begin: 59395, end: 59400 } },
          // Arabic math alphabetics
          { astral: { begin: 126464, end: 126719 }, private: { begin: 59648, end: 59903 } }
        ];
        function mapToPrivate(s) {
          let u = "";
          for (let i = 0; i < s.length; i++) {
            let cp = s.codePointAt(i);
            if (cp <= 65535) {
              if (cp >= 8320 && cp <= 8329 && i >= 2 && (s[i - 1] == "/" || s[i - 1] == "\u2044")) {
                let j = i - 2;
                let numerator = "";
                while (j >= 0) {
                  let digit = foldSupDigit(s[j]);
                  if (!digit)
                    break;
                  numerator = digit + numerator;
                  j--;
                }
                j++;
                let k2 = i;
                let denominator = "";
                if (i - j >= 2) {
                  while (k2 < s.length) {
                    if (!inRange("\u2080", s[k2], "\u2089"))
                      break;
                    denominator += String.fromCharCode(s[k2].codePointAt(0) - 8272);
                    k2++;
                  }
                  if (k2 - i >= 1) {
                    u = u.substring(0, u.length - (i - j)) + " " + numerator + "\u2298" + denominator + " ";
                    i = k2 - 1;
                    continue;
                  }
                }
              } else if (s[i] == "\u24DC") {
                if (s[i + 1] == "{") {
                  let k2 = s.indexOf("}", i + 2);
                  if (k2 == -1) {
                    i++;
                    continue;
                  }
                  s = s.substring(0, i + 1) + s.substring(i + 2, k2) + s.substring(k2 + 1);
                }
                if (s[i + 1] == "\\") {
                  let cw, body;
                  [cw, body, i] = getMacro(s, i);
                  if (cw) {
                    if (body) {
                      controlWords[cw] = body;
                      binarySearchInsert(keys, cw);
                      if (!ummlConfig.customControlWords)
                        ummlConfig.customControlWords = {};
                      ummlConfig.customControlWords[cw] = body;
                    } else {
                      delete controlWords[cw];
                      delete keys[cw];
                      delete ummlConfig.customControlWords[cw];
                    }
                    if (!testing)
                      console.log("cw: " + cw + ", body: " + body);
                    i--;
                    continue;
                  }
                } else {
                  let val;
                  [val, i] = applyMacro(s, i + 1);
                  u += val;
                  continue;
                }
              }
              u += s[i];
              continue;
            }
            let found = false;
            for (let m of astralPrivateMap) {
              if (m.astral.begin <= cp && cp <= m.astral.end) {
                u += String.fromCodePoint(m.private.begin + (cp - m.astral.begin));
                found = true;
                break;
              }
            }
            if (!found)
              u += s[i] + s[i + 1];
            i++;
          }
          return u;
        }
        function mapFromPrivate(s) {
          return Array.from(s).map((c2) => {
            let cp = c2.codePointAt(0);
            if (cp < 57344 || 63743 < cp) {
              return c2;
            }
            for (let m of astralPrivateMap) {
              if (m.private.begin <= cp && cp <= m.private.end) {
                c2 = String.fromCodePoint(m.astral.begin + (cp - m.private.begin));
                break;
              }
            }
            return c2;
          }).join("");
        }
        function astMapFromPrivate(ast) {
          if (ast == null) {
            return null;
          } else if (Array.isArray(ast)) {
            return ast.map((e) => astMapFromPrivate(e));
          } else if (typeof ast === "string") {
            return mapFromPrivate(ast);
          } else {
            for (let [key, value] of Object.entries(ast)) {
              ast[key] = astMapFromPrivate(value);
            }
            return ast;
          }
        }
        function SimpleTracer() {
          this.traceLog = [];
          this.indent = 0;
          this.log = (event) => {
            this.traceLog.push(
              event.location.start.line + ":" + event.location.start.column + " " + event.type.padEnd(10, " ") + " " + "  ".repeat(this.indent) + event.rule
            );
          };
          this.trace = (event) => {
            switch (event.type) {
              case "rule.enter":
                this.log(event);
                this.indent++;
                break;
              case "rule.match":
              case "rule.fail":
                this.indent--;
                this.log(event);
                break;
            }
          };
          this.reset = () => {
            this.traceLog = [];
          };
          this.traceLogHTML = () => {
            return this.traceLog.map((line) => {
              if (line.indexOf("rule.match") !== -1) {
                return '<span class="match">' + line + "</span>";
              } else if (line.indexOf("rule.fail") !== -1) {
                return '<span class="fail">' + line + "</span>";
              } else {
                return line;
              }
            });
          };
        }
        function matrixRows(n, m) {
          const b = [];
          let fIdentity = false;
          if (!m) {
            m = n;
            fIdentity = true;
          }
          for (let i = 0; i < n; i++) {
            const a2 = [];
            for (let j = 0; j < m; j++) {
              let x = "\u2B1A";
              if (fIdentity)
                x = i == j ? 1 : 0;
              a2.push({ expr: [[{ number: x }]] });
            }
            b.push({ mrow: a2 });
          }
          return { mrows: b };
        }
        function parse(unicodemath) {
          if (ummlConfig && ummlConfig.resolveControlWords)
            unicodemath = resolveCW(unicodemath);
          unicodemath = mapToPrivate(unicodemath);
          let uast;
          if (!ummlParser)
            ummlParser = globalThis.ummlParser;
          if (!ummlConfig || !ummlConfig.tracing) {
            uast = ummlParser.parse(unicodemath);
          } else {
            let tracer = new SimpleTracer();
            try {
              uast = ummlParser.parse(unicodemath, { tracer });
            } finally {
              if (output_trace) {
                output_trace.innerHTML = tracer.traceLogHTML().join("\n");
              }
              tracer.reset();
            }
          }
          uast = astMapFromPrivate(uast);
          return uast;
        }
        function k(ast) {
          return Object.keys(ast)[0];
        }
        function v(ast) {
          return Object.values(ast)[0];
        }
        function noAttr(v2) {
          return { attributes: {}, content: v2 };
        }
        function withAttrs(attrs, v2) {
          return { attributes: attrs, content: v2 };
        }
        function clone(object) {
          if (object !== Object(object)) return object;
          const _object = Array.isArray(object) ? [] : Object.create(Object.getPrototypeOf(object));
          Reflect.ownKeys(object).forEach(
            (key) => defineProp(_object, key, { value: clone(object[key]) }, object)
          );
          return _object;
          function defineProp(object2, key, descriptor = {}, copyFrom = {}) {
            const { configurable: _configurable, writable: _writable } = Object.getOwnPropertyDescriptor(object2, key) || { configurable: true, writable: true };
            const test = _configurable && (_writable === void 0 || _writable);
            if (!test || arguments.length <= 2) return test;
            const basisDesc = Object.getOwnPropertyDescriptor(copyFrom, key) || { configurable: true, writable: true };
            ["get", "set", "value", "writable", "enumerable", "configurable"].forEach(
              (attr) => descriptor[attr] === void 0 && (descriptor[attr] = basisDesc[attr])
            );
            const { get, set, value, writable, enumerable, configurable } = descriptor;
            return Object.defineProperty(object2, key, __spreadValues({
              enumerable,
              configurable
            }, get || set ? { get, set } : { value, writable }));
          }
        }
        function naryOptions(mask) {
          if (mask < 0 || mask > 159)
            throw "nary mask is not between 0 and 159";
          let options = [];
          switch (mask % 4) {
            case 0:
              options.push("nLimitsDefault");
              break;
            case 1:
              options.push("nLimitsUnderOver");
              break;
            case 2:
              options.push("nLimitsSubSup");
              break;
            case 3:
              options.push("nUpperLimitAsSuperScript");
              break;
          }
          mask -= mask % 4;
          switch (mask % 32) {
            case 0:
              break;
            case 4:
              options.push("nLimitsOpposite");
              break;
            case 8:
              options.push("nShowLowLimitPlaceHolder");
              break;
            case 12:
              options.push("nLimitsOpposite");
              options.push("nShowLowLimitPlaceHolder");
              break;
            case 16:
              options.push("nShowUpLimitPlaceHolder");
              break;
            case 20:
              options.push("nLimitsOpposite");
              options.push("nShowUpLimitPlaceHolder");
              break;
            case 24:
              options.push("nShowLowLimitPlaceHolder");
              options.push("nShowUpLimitPlaceHolder");
              break;
            case 28:
              options.push("nLimitsOpposite");
              options.push("nShowLowLimitPlaceHolder");
              options.push("nShowUpLimitPlaceHolder");
              break;
          }
          mask -= mask % 32;
          if (mask == 64) {
            options.push("fDontGrowWithContent");
          } else if (mask == 128) {
            options.push("fGrowWithContent");
          }
          return options;
        }
        function enclosureAttrs(mask, symbol) {
          if (mask < 0 || mask > 255)
            throw "enclosure mask is not between 0 and 255";
          let ret = "";
          if (mask != null) {
            mask ^= 15;
            let binMask = mask.toString(2).split("").reverse().join("");
            let classes = [];
            for (let i = binMask.length - 1; i >= 0; i--) {
              if (binMask[i] == "1")
                classes.push(maskClasses[Math.pow(2, i)]);
            }
            ret = classes.join(" ");
          } else if (symbol != null) {
            ret += symbolClasses[symbol];
          }
          return ret;
        }
        function abstractBoxOptions(mask) {
          let options = [];
          switch (mask % 2) {
            case 0:
              options.push("nAlignBaseline");
              break;
            case 1:
              options.push("nAlignCenter");
              break;
          }
          mask -= mask % 4;
          switch (mask % 32) {
            case 0:
              options.push("nSpaceDefault");
              break;
            case 4:
              options.push("nSpaceUnary");
              break;
            case 8:
              options.push("nSpaceBinary");
              break;
            case 12:
              options.push("nSpaceRelational");
              break;
            case 16:
              options.push("nSpaceSkip");
              break;
            case 20:
              options.push("nSpaceOrd");
              break;
            case 24:
              options.push("nSpaceDifferential");
              break;
          }
          mask -= mask % 32;
          switch (mask % 128) {
            case 0:
              options.push("nSizeDefault");
              break;
            case 32:
              options.push("nSizeText");
              break;
            case 64:
              options.push("nSizeScript");
              break;
            case 96:
              options.push("nSizeScriptScript");
              break;
          }
          mask -= mask % 128;
          if (mask != 0) {
            if (mask % 128 == 0) {
              options.push("fBreakable");
            }
            if (mask % 256 == 0) {
              options.push("fXPositioning");
            }
            if (mask % 512 == 0) {
              options.push("fXSpacing");
            }
          }
          return options;
        }
        const overlays = ["\u0334", "\u0335", "\u0336", "\u0337", "\u0338", "\u20D2", "\u20D3", "\u20D8", "\u20D9", "\u20DA", "\u20DD", "\u20DE", "\u20DF", "\u20E0", "\u20E2", "\u20E3", "\u20E4", "\u20E5", "\u20E6", "\u20EA", "\u20EB"];
        const belows = ["\u0316", "\u0317", "\u0318", "\u0319", "\u031C", "\u031D", "\u031E", "\u031F", "\u0320", "\u0321", "\u0322", "\u0323", "\u0324", "\u0325", "\u0326", "\u0327", "\u0328", "\u0329", "\u032A", "\u032B", "\u032C", "\u032D", "\u032E", "\u032F", "\u0330", "\u0331", "\u0332", "\u0333", "\u0339", "\u033A", "\u033B", "\u033C", "\u0345", "\u0347", "\u0348", "\u0349", "\u034D", "\u034E", "\u0353", "\u0354", "\u0355", "\u0356", "\u0359", "\u035A", "\u035C", "\u035F", "\u0362", "\u20E8", "\u20EC", "\u20ED", "\u20EE", "\u20EF"];
        function diacriticPosition(d) {
          if (overlays.includes(d))
            return 0;
          if (belows.includes(d))
            return -1;
          return 1;
        }
        function fontSize(n) {
          return Math.pow(1.25, n) + "em";
        }
        const variants = {
          "us-tech": { "\u2145": "\u{1D437}", "\u2146": "\u{1D451}", "\u2147": "\u{1D452}", "\u2148": "\u{1D456}", "\u2149": "\u{1D457}" },
          "us-patent": { "\u2145": "\u2145", "\u2146": "\u2146", "\u2147": "\u2147", "\u2148": "\u2148", "\u2149": "\u2149" },
          "euro-tech": { "\u2145": "D", "\u2146": "d", "\u2147": "e", "\u2148": "i", "\u2149": "j" }
        };
        function doublestruckChar(value) {
          if (ummlConfig && ummlConfig.doubleStruckMode && ummlConfig.doubleStruckMode in variants) {
            return variants[ummlConfig.doubleStruckMode][value];
          }
          return variants["us-tech"][value];
        }
        function transposeChar() {
          return ummlConfig && ummlConfig.transposeChar ? ummlConfig.transposeChar : "T";
        }
        function dropOutermostParens(uast) {
          if (uast.expr)
            return { expr: dropOutermostParens(uast.expr) };
          if (Array.isArray(uast)) {
            if (uast.length == 1)
              return [dropOutermostParens(uast[0])];
            if (uast.length == 2 && uast[0].bracketed && uast[1].intend)
              return [dropOutermostParens(uast[0]), uast[1]];
          }
          if (!uast.bracketed)
            return uast;
          if (v(uast).open == "(" && v(uast).close == ")" && !v(uast).content.separated)
            return v(uast).content;
          return uast;
        }
        function dropSingletonLists(uast) {
          if (Array.isArray(uast) && uast.length == 1)
            return dropSingletonLists(uast[0]);
          return uast;
        }
        const brackets = { "\u24A8": "()", "\u24A9": "\u2016\u2016", "\u24E2": "[]", "\u24C8": "{}", "\u24B1": "||" };
        function isCharsButNotFunction(value) {
          return value.chars && value.chars[0] != "\u2132" && !isFunctionName(value.chars);
        }
        function preprocess(dsty, uast, index, arr) {
          if (Array.isArray(uast)) {
            for (let i2 = 0; i2 < uast.length; i2++) {
              uast[i2] = preprocess(dsty, uast[i2], i2, uast);
            }
          }
          let base;
          let i;
          let key = k(uast);
          let value = v(uast);
          let opClose, opOpen;
          let ret;
          let type;
          let val;
          var intent = dsty.intent;
          var arg = dsty.arg;
          if (!arg)
            arg = uast.arg;
          if (!intent)
            intent = uast.intent;
          dsty.intent = dsty.arg = "";
          switch (key) {
            case "unicodemath":
              return { unicodemath: { content: preprocess(dsty, value.content), eqnumber: value.eqnumber } };
            case "expr":
              return { expr: preprocess(dsty, value) };
            case "element":
              return { element: preprocess(dsty, value) };
            case "array":
              return { array: preprocess(dsty, value) };
            case "arows":
              return { arows: preprocess(dsty, value) };
            case "arow":
              let currAcol = [];
              ret = [];
              i = 0;
              if (value[0] == null)
                i = 1;
              for (; i < value.length; i++) {
                currAcol.push(!(i % 2) ? { aaligngroup: null } : { aalignmark: null });
                currAcol.push(preprocess(dsty, value[i]));
              }
              if (currAcol.length > 0)
                ret.push({ acol: currAcol });
              return { arow: ret };
            case "specialMatrix":
              type = value[2];
              value = matrixRows(value[0], value[1]);
              if (emitDefaultIntents) {
                let val2 = matrixIntents[type];
                if (val2)
                  intent = val2;
              }
              if (type != "\u25A0") {
                opOpen = brackets[type][0];
                opClose = brackets[type][1];
                return { bracketed: { open: opOpen, close: opClose, intent, arg, content: { matrix: preprocess(dsty, value) } } };
              }
            // Fall through to "matrix"
            case "matrix":
              return { matrix: preprocess(dsty, value) };
            case "mrows":
              return { mrows: preprocess(dsty, value) };
            case "mrow":
              return { mrow: value.map((c2) => ({ mcol: preprocess(dsty, c2) })) };
            case "nary":
              let options = naryOptions(value.mask);
              value = clone(value);
              if (options.includes("nLimitsOpposite")) {
                if ("low" in value.limits.script && "high" in value.limits.script) {
                  let tmp = value.limits.script.high;
                  value.limits.script.high = value.limits.script.low;
                  value.limits.script.low = tmp;
                } else if ("low" in value.limits.script) {
                  value.limits.script.high = value.limits.script.low;
                  delete value.limits.script.low;
                } else if ("high" in value.limits.script) {
                  value.limits.script.low = value.limits.script.high;
                  delete value.limits.script.high;
                } else {
                }
              }
              if (options.includes("nShowLowLimitPlaceHolder")) {
                if (!("low" in value.limits.script))
                  value.limits.script.low = { operator: "\u2B1A" };
              }
              if (options.includes("nShowUpLimitPlaceHolder")) {
                if (!("high" in value.limits.script))
                  value.limits.script.high = { operator: "\u2B1A" };
              }
              if (options.includes("fDontGrowWithContent")) {
                value.naryand = { smash: { symbol: "\u2B06", of: value.naryand } };
              } else if (options.includes("fGrowWithContent")) {
              }
              let op = v(value.limits.script.base);
              let isInt = isIntegral(op);
              if (options.includes("nLimitsUnderOver")) {
                value.limits.script.type = "abovebelow";
              } else if (options.includes("nLimitsSubSup")) {
                value.limits.script.type = "subsup";
              } else if (options.includes("nUpperLimitAsSuperScript")) {
                if (value.limits.script.type != "subsup" && "high" in value.limits.script) {
                  let high = value.limits.script.high;
                  delete value.limits.script.high;
                  value.limits.script.base = { script: { type: "subsup", base: value.limits.script.base, high } };
                }
              } else if (dsty.display && !isInt) {
                value.limits.script.type = "abovebelow";
              }
              if (value.naryand.binom && arr != void 0 && index < arr.length - 1 && Array.isArray(arr[index + 1])) {
                let naryand = arr[index + 1];
                naryand.unshift(value.naryand);
                value.naryand = naryand;
                arr.splice(index + 1, 1);
              } else if (isInt && arr != void 0 && index < arr.length && Array.isArray(arr[index + 1])) {
                let next = arr[index + 1][0];
                if (next.primed)
                  next = next.primed.base;
                if (next.atoms && Array.isArray(next.atoms) && next.atoms[0].chars && next.atoms[0].chars[0] == "\u2146") {
                  if (Array.isArray(value.naryand))
                    value.naryand.push(arr[index + 1][0]);
                  else
                    value.naryand = [value.naryand, arr[index + 1][0]];
                  arr.splice(index + 1, 1);
                }
              }
              value.limits = preprocess(dsty, value.limits);
              value.naryand = preprocess(dsty, value.naryand);
              let isArr = Array.isArray(value.naryand);
              if (isArr && value.naryand.length == 1 && value.naryand[0].bracketed && !value.naryand[0].bracketed.open) {
                let val2 = value.naryand[0].bracketed.content;
                if (val2.expr && Array.isArray(val2.expr) && val2.expr.length == 1)
                  value.naryand = val2.expr[0];
                isArr = false;
              }
              if (useMfenced && !isArr) {
                value.naryand = [value.naryand];
              }
              if (!intent && emitDefaultIntents) {
                let arg0 = getScript(value.limits.script.low, "$l");
                let arg1 = getScript(value.limits.script.high, "$h");
                intent = ":nary(" + arg0 + "," + arg1 + ",$naryand)";
                value.naryand.arg = "naryand";
                if (arg0 == "$l")
                  value.limits.script.low.arg = arg0.substring(1);
                if (arg1 == "$h")
                  value.limits.script.high.arg = arg1.substring(1);
              }
              return { nary: {
                mask: value.mask,
                limits: value.limits,
                intent,
                arg,
                naryand: value.naryand
              } };
            case "negatedoperator":
              return value in negs ? { operator: negs[value] } : { negatedoperator: value };
            case "phantom":
              return { phantom: { mask: value.mask, symbol: value.symbol, intent, arg, of: preprocess(dsty, value.of) } };
            case "smash":
              return { smash: { symbol: value.symbol, intent, arg, of: preprocess(dsty, value.of) } };
            case "fraction":
              if (value.symbol == "/" && !intent && !arg && emitDefaultIntents) {
                let [chDifferential0, order0, arg0] = getDifferentialInfo(value.of, 0);
                if (chDifferential0) {
                  let [chDifferential1, order1, wrt] = getDifferentialInfo(value.of, 1);
                  if (chDifferential0 == chDifferential1 && order0 == order1) {
                    if (!arg0) {
                      if (Array.isArray(value.of[1])) {
                        let val2 = value.of[1][0];
                        if (val2.function && val2.function.f.atoms && val2.function.f.atoms.chars) {
                          let arg2 = val2.function.of;
                          value.of[1][0] = { atoms: { chars: value.of[1][0].function.f.atoms.chars.split(",").join("") } };
                          arr.splice(index + 1, 0, arg2);
                        }
                      }
                      if (Array.isArray(value.of[0]) && order0 == 1 && value.of[0][0].script) {
                        arg0 = "$f";
                      }
                      if (index + 1 < arr.length) {
                        let ele = arr[index + 1];
                        if (ele.operator && ele.operator == "\u2061")
                          ele = arr[index + 2];
                        if (Array.isArray(ele)) {
                          if (ele.length == 1 && ele[0].atoms)
                            ele[0].atoms.arg = "$f";
                          else
                            ele.unshift({ arg: "f" });
                          arg0 = "$f";
                        }
                      }
                    }
                    if (arg0.startsWith("$") || order0.startsWith("$")) {
                      let ofDiff = value.of;
                      let s = ofDiff[0][0];
                      if (s.script) {
                        if (Array.isArray(s.script.high)) {
                          if (order0.startsWith("$")) {
                            if (s.script.high[0].bracketed)
                              s.script.high[0].bracketed.arg = order0.substring(1);
                            else if (s.script.high[0].atoms)
                              s.script.high[0].atoms.arg = order0.substring(1);
                          } else if (arg0.startsWith("$")) {
                            if (ofDiff[0].length == 1) {
                              s.script.arg = arg0.substring(1);
                            } else if (ofDiff[0][1].primed) {
                              ofDiff[0][1].primed.arg = arg0.substring(1);
                            }
                          }
                        } else if (ofDiff[0].length == 2) {
                          if (ofDiff[0][1].script) {
                            ofDiff[0][1].script.arg = arg0.substring(1);
                          } else if (ofDiff[0][1].primed) {
                            ofDiff[0][1].primed.arg = arg0.substring(1);
                          } else if (ofDiff[0][1].function) {
                            ofDiff[0][1].arg = arg0.substring(1);
                          }
                        } else if (s.script.low) {
                          s.script.arg = arg0.substring(1);
                        }
                        if (ofDiff[0].length == 3 && ofDiff[0][1].atoms && ofDiff[0][2].bracketed) {
                          value.of[0] = [s, [
                            { arg: arg0.substring(1) },
                            ofDiff[0][1],
                            ofDiff[0][2]
                          ]];
                        } else if (ofDiff[0].length == 2) {
                          value.of[0] = [s, ofDiff[0][1]];
                        }
                      } else if (s.primed) {
                        s.primed.arg = arg0.substring(1);
                      } else if (s.function) {
                        s.arg = arg0.substring(1);
                      } else if (ofDiff[0].length == 2 && // 𝑑𝑓(𝑥)/𝑑𝑥
                      s.atoms && ofDiff[0][1].bracketed) {
                        let ch = getCh(s.atoms[0].chars, 0);
                        if (s.atoms[0].chars.length > ch.length) {
                          value.of[0] = [{ atoms: [{ chars: ch }] }, [
                            { arg: arg0.substring(1) },
                            { atoms: [{ chars: getCh(s.atoms[0].chars, ch.length) }] },
                            ofDiff[0][1]
                          ]];
                        }
                      }
                    }
                    intent = "\u2202\u{1D715}".includes(chDifferential0) ? "partial-derivative" : "derivative";
                    intent += "(" + order0 + "," + arg0 + "," + wrt + ")";
                    return { fraction: { symbol: value.symbol, intent, of: preprocess(dsty, value.of) } };
                  }
                }
              }
              return { fraction: { symbol: value.symbol, intent, arg, of: preprocess(dsty, value.of) } };
            case "unicodefraction":
              let uFrac = unicodeFractions[value];
              return uFrac == void 0 ? value : { fraction: { symbol: "\u2298", of: [{ number: uFrac[0] }, { number: uFrac[1] }] } };
            case "atop":
              value = preprocess(dsty, value);
              if (intent)
                value.intent = intent;
              if (arg)
                value.arg = arg;
              return { atop: value };
            case "binom":
              value.top = preprocess(dsty, value.top);
              value.bottom = preprocess(dsty, value.bottom);
              if (!intent && emitDefaultIntents) {
                let top = getVariable(value.top);
                let bottom = getVariable(value.bottom);
                intent = "binomial-coefficient(";
                if (top[0] == "$") {
                  intent += "$t,";
                  value.top.arg = "t";
                } else {
                  intent += top + ",";
                }
                if (bottom[0] == "$") {
                  intent += "$b)";
                  value.bottom.arg = "b";
                } else {
                  intent += bottom + ")";
                }
              }
              return { bracketed: {
                intent,
                arg,
                open: "(",
                close: ")",
                content: { atop: [value.top, value.bottom] }
              } };
            case "script":
              value.base.inscript = true;
              ret = { type: value.type, base: preprocess(dsty, value.base) };
              if (intent)
                ret.intent = intent;
              if (arg)
                ret.arg = arg;
              if (value.arg)
                ret.arg = value.arg;
              switch (value.type) {
                case "subsup":
                  base = dropSingletonLists(value.base);
                  if (index > 0) {
                    let intend = arr[index - 1].intend;
                    if (intend && intend.symbol == "\u24B6") {
                      base.selanchor = intend.value;
                      ret.base = base;
                    }
                  }
                  if (base.intend && base.intend.op == "\u24B6") {
                    val = base.intend.intent.text;
                    ret.base = arr[index - 1];
                    ret.high = value.high;
                    ret.low = value.low;
                    arr[index - 1] = { intend: { anchor: val } };
                  } else if (base.primed) {
                    let primes = { operator: processPrimes(base.primed.primes) };
                    if ("low" in value) {
                      ret.low = preprocess(dsty, value.low);
                    }
                    if ("high" in value) {
                      ret.high = [primes, preprocess(dsty, value.high)];
                    } else {
                      ret.high = primes;
                    }
                    base = ret.base = base.primed.base;
                  } else {
                    if ("low" in value) {
                      ret.low = preprocess(dsty, value.low);
                    }
                    if ("high" in value) {
                      ret.high = preprocess(dsty, value.high);
                      if (isTranspose(ret.high))
                        ret.high[0].atoms.intent = "transpose";
                    }
                  }
                  if (k(base) != "atoms" || base.atoms.funct != void 0)
                    break;
                  let n = base.atoms.length;
                  if (n == void 0)
                    break;
                  let str = base.atoms[n - 1].chars;
                  if (str == void 0)
                    break;
                  let cch = str.length;
                  let fn = foldMathItalics(str);
                  if (isFunctionName(fn)) {
                    if (fn.length < cch)
                      ret.base.atoms[0].chars = fn;
                    break;
                  }
                  let cchCh = str[cch - 1] >= "\uDC00" ? 2 : 1;
                  if (cch > cchCh) {
                    ret.base.atoms[0].chars = str.substring(cch - cchCh);
                    delete ret.base.selanchor;
                    return [
                      { atoms: { chars: str.substring(0, cch - cchCh) } },
                      { script: ret }
                    ];
                  }
                  if (ret.intent || str[0] != "\u2145" && !str.startsWith("\u{1D715}") || !emitDefaultIntents) {
                    break;
                  }
                  let order = "";
                  if (ret.high) {
                    if (str[0] != "\u2145") {
                      break;
                    }
                    if (Array.isArray(ret.high) || ret.high.expr)
                      order = getOrder(ret.high);
                  }
                  n = 1;
                  let chars1 = "";
                  if (ret.low) {
                    let chars = getChars(ret.low[0]);
                    let cch2 = chars.length;
                    for (let i2 = 0; i2 < cch2; ) {
                      let ch = getCh(chars, i2);
                      chars1 += ch;
                      i2 += ch.length;
                      if (i2 < chars.length && !isPrime(chars[i2])) {
                        chars1 += ",";
                        n++;
                      }
                    }
                  }
                  if (str[0] != "\u2145" && !n)
                    break;
                  if (!order)
                    order = n;
                  let darg = "";
                  if (arr.length - 1 > index) {
                    if (arr.length - 2 == index || !arr[index + 2].bracketed) {
                      arr[index + 1].arg = "f";
                      darg = "$f";
                    } else {
                      arr[index + 1] = [{ arg: "f" }, arr[index + 1], arr[index + 2]];
                      darg = "$f";
                      arr.splice(index + 2, 1);
                      if (!chars1) {
                        let val2 = arr[index + 1][2].bracketed.content;
                        if (val2.expr)
                          val2 = val2.expr[0];
                        chars1 = getChars(val2);
                      }
                    }
                  }
                  if (darg) {
                    ret.intent = str[0] == "\u2145" ? "derivative" : "partial-derivative";
                    ret.intent += "(" + order + "," + darg + "," + chars1 + ")";
                  }
                  break;
                case "pre":
                  if ("prelow" in value) {
                    ret.prelow = preprocess(dsty, value.prelow);
                  }
                  if ("prehigh" in value) {
                    ret.prehigh = preprocess(dsty, value.prehigh);
                    if (isTranspose(ret.prehigh))
                      ret.prehigh[0].atoms.intent = "transpose";
                  }
                  base = dropSingletonLists(ret.base);
                  if (base.script && base.script.type == "subsup") {
                    if ("low" in base.script) {
                      ret.low = preprocess(dsty, base.script.low);
                    }
                    if ("high" in base.script) {
                      ret.high = preprocess(dsty, base.script.high);
                    }
                    ret.base = preprocess(dsty, base.script.base);
                  }
                  break;
                case "abovebelow":
                  if (index > 0) {
                    let intend = arr[index - 1].intend;
                    if (intend && intend.symbol == "\u24B6") {
                      console.log("intend.value = " + intend.value);
                      ret.base.selanchor = intend.value;
                    }
                  }
                  if ("low" in value) {
                    ret.low = preprocess(dsty, value.low);
                  }
                  if ("high" in value) {
                    ret.high = preprocess(dsty, value.high);
                  }
                  break;
                default:
                  throw "invalid or missing script type";
              }
              return { script: ret };
            case "enclosed":
              if (Array.isArray(value.of) && value.of[0].colored && value.of[0].colored.color == "#F01") {
                value.of.unshift({ operator: value.symbol });
                return value.of;
              }
              if (value.symbol == "\u24B6" || value.symbol == "\u24BB") {
                val = "0";
                if (value.of && value.of.expr) {
                  let i2 = value.of.expr.length - 1;
                  val = value.of.expr[i2][0].number;
                  if (i2 > 0)
                    val = "-" + val;
                }
                return { intend: { symbol: value.symbol, value: val, op: value.mask } };
              }
              if (value.symbol >= "\u2571" && value.symbol <= "\u2573") {
                value.mask = value.symbol == "\u2571" ? 79 : value.symbol == "\u2572" ? 143 : 207;
              }
              return { enclosed: { mask: value.mask, symbol: value.symbol, intent, arg, of: preprocess(dsty, value.of) } };
            case "abstractbox":
              return { abstractbox: { mask: value.mask, of: preprocess(dsty, value.of) } };
            case "hbrack":
              return { hbrack: { intent, arg, bracket: value.bracket, of: preprocess(dsty, value.of) } };
            case "intend":
              if (value.content.expr && value.content.expr.length > 1) {
                let c2 = preprocess(dsty, v(value.content));
                if (value.op == "\u24D8") {
                  c2.intent = value.intent.text;
                  if (c2.intent == "cardinality")
                    c2.intent += "($a)";
                  if (arg)
                    c2.arg = arg;
                } else {
                  c2.arg = value.intent.text;
                  if (intent)
                    c2.intent = intent;
                }
                return c2;
              }
              val = value.intent.text;
              switch (value.op) {
                case "\u24D8":
                  dsty.intent = val;
                  if (dsty.intent == "cardinality")
                    dsty.intent += "($a)";
                  if (arg)
                    dsty.arg = arg;
                  break;
                case "\u24D0":
                  dsty.arg = val;
                  if (intent)
                    dsty.intent = intent;
              }
              return preprocess(dsty, v(value.content));
            case "root":
              return { root: { intent, arg, degree: value.degree, of: preprocess(dsty, value.of) } };
            case "sqrt":
              value = preprocess(dsty, value);
              if (Array.isArray(value) && (value[0].colored && value[0].colored.color == "#F01" || value[0].intend && value.length == 1)) {
                value.unshift({ operator: "\u221A" });
                return value;
              }
              if (intent)
                value.intent = intent;
              if (arg)
                value.arg = arg;
              return { sqrt: value };
            case "function":
              let valuef = clone(value.f);
              if (value.f.script) {
                let s = valuef.script;
                let f = s.base.atoms.chars;
                if (dsty.display && s.type == "subsup" && s.low && ["det", "gcd", "inf", "lim", "lim\xA0inf", "lim\xA0sup", "max", "min", "Pr", "sup"].includes(f)) {
                  if (!s.high) {
                    s.type = "abovebelow";
                  } else {
                    s = { base: { script: { base: s.base, type: s.type, high: s.high } }, type: "abovebelow", low: s.low };
                  }
                }
                valuef.script = s;
              }
              let ofFunc = preprocess(dsty, value.of);
              if (Array.isArray(ofFunc)) {
                let x = ofFunc[0];
                if (Array.isArray(x))
                  x = x[0];
                if (x && x.atoms) {
                  let ch = x.atoms[0].chars;
                  if (ch[0] == "\u24A1") {
                    if (ch.length == 1)
                      ofFunc[0].shift();
                    else
                      ofFunc[0].atoms[0].chars = ch.substring(1);
                    ofFunc = { bracketed: { open: "(", close: ")", content: ofFunc } };
                  }
                } else if (x && x.bracketed && !x.bracketed.open) {
                  let val2 = x.bracketed.content;
                  if (val2.expr && Array.isArray(val2.expr) && val2.expr.length == 1) {
                    val2 = val2.expr[0];
                    if (Array.isArray(val2) && val2.length == 1)
                      ofFunc = val2[0];
                  }
                }
              }
              let extra = [];
              if (valuef.atoms && valuef.atoms.chars) {
                let chars = valuef.atoms.chars.split(",");
                valuef.atoms.chars = chars.pop();
                if (chars.length) {
                  extra.push({ atoms: { chars: chars.join("") } });
                }
              }
              ret = { function: { f: preprocess(dsty, valuef), intent, arg, of: ofFunc } };
              if (extra.length) {
                extra.push(ret);
                return extra;
              }
              return ret;
            case "negatedoperator":
              return value in negs ? { operator: negs[value] } : { negatedoperator: value };
            case "sizeoverride":
              return { sizeoverride: { size: value.size, of: preprocess(dsty, value.of) } };
            case "colored":
              return { colored: { color: foldMathItalics(value.color), of: preprocess(dsty, value.of) } };
            case "bgcolored":
              return { bgcolored: { color: foldMathItalics(value.color), of: preprocess(dsty, value.of) } };
            case "primed":
              if (value.arg)
                arg = value.arg;
              base = preprocess(dsty, value.base);
              if (!uast.inscript && base.atoms && Array.isArray(base.atoms) && base.atoms[0].chars) {
                let chars = base.atoms[0].chars;
                let cch = chars.length;
                let cchCh = chars[cch - 1] >= "DC00" ? 2 : 1;
                if (cch > cchCh) {
                  base.atoms[0].chars = chars.substring(cch - cchCh);
                  return [
                    { atoms: { chars: chars.substring(0, cch - cchCh) } },
                    { primed: { base, intent, arg, primes: value.primes } }
                  ];
                }
                if (intent == "derivative") {
                  intent = "derivative(" + String.fromCodePoint(value.primes + 48) + "," + chars;
                  if (index < arr.length - 1 && arr[index + 1].bracketed) {
                    let val2 = arr[index + 1].bracketed.content;
                    let wrt = "";
                    if (val2.expr && Array.isArray(val2.expr))
                      val2 = val2.expr[0];
                    if (Array.isArray(val2))
                      val2 = val2[0];
                    if (val2.primed) {
                      wrt = processPrimes(val2.primed.primes);
                      val2 = val2.primed.base;
                    }
                    if (val2.atoms && Array.isArray(val2.atoms)) {
                      wrt = val2.atoms[0].chars + wrt;
                      intent += "(" + wrt + ")," + wrt + ")";
                    }
                  } else {
                    intent += ",)";
                  }
                }
              }
              return { primed: { base, intent, arg, primes: value.primes } };
            case "factorial":
              value = preprocess(dsty, value);
              if (intent)
                value.intent = intent;
              if (arg)
                value.arg = arg;
              return { factorial: value };
            case "atoms":
              if (!value.funct) {
                let chars;
                let darg = "";
                if (Array.isArray(value) && isCharsButNotFunction(value[0])) {
                  chars = value[0].chars = italicizeCharacters(value[0].chars);
                } else if (isCharsButNotFunction(value)) {
                  chars = value.chars = italicizeCharacters(value.chars);
                }
                if (chars && chars[0] == "\u2145" && chars.length > 1 && !intent && emitDefaultIntents) {
                  if (arr.length - 1 > index && arr[index + 1].bracketed) {
                    let val2 = arr[index + 1].bracketed.content.expr;
                    if (val2 && Array.isArray(val2))
                      val2 = val2[0];
                    darg = getChars(val2);
                    if (darg == "undefined") {
                      darg = "$x";
                      if (Array.isArray(val2))
                        val2 = val2[0];
                      val2.arg = "x";
                    }
                  }
                  intent = "derivative(1," + chars.substring(1) + "," + darg + ")";
                }
              }
              if (!arg && value.arg)
                arg = value.arg;
              value = preprocess(dsty, value);
              if (intent)
                value.intent = intent;
              if (arg)
                value.arg = arg;
              return { atoms: value };
            case "diacriticized":
              return { diacriticized: { base: preprocess(dsty, value.base), diacritics: value.diacritics } };
            case "spaces":
              return { spaces: preprocess(dsty, value) };
            case "bracketedMatrix":
              type = value.type;
              opOpen = brackets[type][0];
              opClose = brackets[type][1];
              if (!value.intent && emitDefaultIntents) {
                val = matrixIntents[type];
                if (val)
                  value.intent = val;
              }
              return { bracketed: {
                open: opOpen,
                close: opClose,
                intent: value.intent,
                arg,
                content: preprocess(dsty, value.content)
              } };
            case "bracketed":
              if (value.content.separated) {
                let sep = value.content.separated.separator;
                if (value.open == "\u27E8" && sep == "\u2502" && value.close == "\u27E9")
                  sep = "|";
                value.content = { separated: { separator: sep, of: preprocess(dsty, value.content.separated.of) } };
              } else {
                if (value.intent && value.intent.endsWith("interval") && Array.isArray(value.content) && value.content.length == 3) {
                  let arg0 = getIntervalArg(value.content, 0);
                  let arg1 = getIntervalArg(value.content, 2);
                  if (emitDefaultIntents) {
                    value.intent += "(" + arg0 + "," + arg1 + ")";
                    if (!intent)
                      intent = value.intent;
                  } else {
                    intent = value.intent = "";
                  }
                  value.content = {
                    expr: [
                      getIntervalEndPoint(arg0, value.content[0]),
                      { operator: "," },
                      getIntervalEndPoint(arg1, value.content[2])
                    ]
                  };
                  value.content = preprocess(dsty, value.content);
                } else {
                  value.content = preprocess(dsty, value.content);
                  if (fTeX && !value.open)
                    return value.content;
                  if (!value.intent && value.open == "{" && !value.close && value.content.expr && Array.isArray(value.content.expr) && value.content.expr[0].array) {
                    value.intent = ":cases";
                  }
                  if (!arg && value.arg)
                    arg = value.arg;
                  if (!intent && value.intent) {
                    intent = value.intent;
                    if (intent == "\u24D2") {
                      let arg0 = getAbsArg(value.content);
                      intent += "(" + arg0 + ")";
                      if (arg0 == "$a")
                        value.content.expr.arg = "a";
                    }
                  }
                }
              }
              return { bracketed: {
                open: value.open,
                close: value.close,
                arg,
                intent,
                content: value.content
              } };
            case "operator":
              if (value.length > 1 && value[0] == "\\") {
                value = value[1];
                intent = ":text";
              }
              if (value == "<")
                value = "&lt;";
              else if (value == "\u2026" && index > 0) {
                let o = arr[index - 1].operator;
                if (o && o.content == "+")
                  value = "\u22EF";
              }
              return { [key]: { intent, arg, content: value } };
            case "chars":
            case "comment":
            case "newline":
            case "number":
            case "opnary":
            case "space":
            case "text":
            case "tt":
            default:
              return uast;
          }
        }
        function getAttrs(value, deflt) {
          let attrs = {};
          if (selanchor) {
            attrs.selanchor = selanchor;
            selanchor = null;
          }
          if (value.selanchor)
            attrs.selanchor = value.selanchor;
          if (selfocus) {
            attrs.selfocus = selfocus;
            selfocus = null;
          }
          if (value.selfocus)
            attrs.selfocus = value.selfocus;
          if (value.arg)
            attrs.arg = value.arg;
          if (value.intent)
            attrs.intent = value.intent;
          else if (deflt && emitDefaultIntents)
            attrs.intent = deflt;
          return attrs;
        }
        function getAttrsDoublestruck(ch, str) {
          let attrsDoublestruck = {};
          if (ch != str && emitDefaultIntents)
            attrsDoublestruck.intent = str;
          if (ch <= "z")
            attrsDoublestruck.mathvariant = "normal";
          return attrsDoublestruck;
        }
        function mtransform(dsty, puast) {
          if (Array.isArray(puast) && puast.length) {
            let val2;
            if (puast[0].script)
              val2 = puast[0].script;
            else if (puast[0].primed)
              val2 = puast[0].primed;
            if (val2 && val2.intent && val2.intent.indexOf("derivative") != -1) {
              let attrs2 = getAttrs(val2);
              val2.intent = "";
              return { mrow: withAttrs(attrs2, puast.map((e) => mtransform(dsty, e))) };
            }
            let arg = {};
            if (puast.arg)
              arg = { arg: puast.arg };
            else if (puast[0].arg)
              arg = puast.shift();
            let ret2 = [];
            for (let i = 0; i < puast.length; i++) {
              val2 = mtransform(dsty, puast[i]);
              if (val2)
                ret2.push(val2);
            }
            if (!ret2.length)
              return "";
            return ret2.length == 1 && puast.length > 1 ? ret2[0] : { mrow: withAttrs(arg, ret2) };
          }
          let attrs;
          let key = k(puast);
          let mask;
          let ret = "";
          let selanchor1;
          let str;
          let value = v(puast);
          let val;
          if (value && !value.arg && puast.arg)
            value.arg = puast.arg;
          switch (key) {
            case "unicodemath":
              if (autoBuildUp)
                return mtransform(dsty, value.content);
              attrs = getAttrs(value, "");
              if (dsty & 1)
                attrs.display = "block";
              if (dsty & 2)
                attrs.dir = "rtl";
              if (value.eqnumber == null)
                return { math: withAttrs(attrs, mtransform(dsty, value.content)) };
              let id = value.eqnumber.replace(/(^-\d-|^\d|^-\d|^--)/, "$1").replace(/[\W]/g, "-");
              if (ummlConfig && ummlConfig.forceMathJax || testing) {
                return { math: withAttrs(
                  attrs,
                  { mtable: withAttrs({ displaystyle: true }, { mlabeledtr: withAttrs({ id }, [
                    { mtd: noAttr({ mtext: noAttr(value.eqnumber) }) },
                    { mtd: noAttr(mtransform(dsty, value.content)) }
                  ]) }) }
                ) };
              }
              let attrsEqNo = { intent: ":equation-label", style: "margin-right:1em;position:absolute;right:0em" };
              return { math: withAttrs(
                attrs,
                { mtable: withAttrs({ displaystyle: true }, {
                  mtr: withAttrs({ id }, [
                    { mtd: withAttrs(attrsEqNo, { mtext: noAttr(value.eqnumber) }) },
                    { mtd: noAttr(mtransform(dsty, value.content)) }
                  ])
                }) }
              ) };
            case "newline":
              return { mspace: withAttrs({ linebreak: "newline" }, null) };
            case "expr":
              if (Array.isArray(value) && Array.isArray(value[0])) {
                if (value[0][0].intent || value[0][0].arg) {
                  let c2 = mtransform(dsty, value[0][0]);
                  c2.mrow.attributes = getAttrs(value[0][0], "");
                  return c2;
                }
                if (value[0] && Array.isArray(value[0]) && value[0][0].intend && value[0][0].intend.symbol == "\u24B6") {
                  let n2 = value[0].length;
                  if (n2 == 1 || n2 == 2 && value[0][1].intend && value[0][1].intend.symbol == "\u24BB") {
                    let selarr = value.shift();
                    let c2 = mtransform(dsty, value);
                    if (c2 && c2.mrow) {
                      c2.mrow.attributes.selanchor = selarr[0].intend.value;
                      if (n2 == 2)
                        c2.mrow.attributes.selfocus = value.length;
                      return c2;
                    }
                  }
                }
              }
              return mtransform(dsty, value);
            case "operator":
              attrs = value.content ? getAttrs(value, "") : {};
              val = value.content ? value.content : value;
              if (attrs.intent == ":text" && val == "/") {
                attrs.lspace = "0pt";
                attrs.rspace = "0pt";
              }
              if ("\u2190\u2192\u2194\u21D0\u21D2\u21D4\u21A9\u21AA\u21BC\u21C0\u21BD\u21C1\u22A2\u22A3\u27F5\u27F6\u27F7\u27F8\u27F9\u27FA\u21A6\u22A8".split("").includes(val))
                attrs.stretchy = true;
              return { mo: withAttrs(attrs, val) };
            case "negatedoperator":
              return { mo: noAttr(value + "\u0338") };
            // U+0338 COMBINING LONG SOLIDUS
            //  OVERLAY
            case "element":
              return mtransform(dsty, value);
            case "array":
              value = mtransform(dsty, value);
              attrs = getAttrs(value, ":equations");
              attrs.columnspacing = "0pt";
              return { mtable: withAttrs(attrs, value) };
            case "arows":
              return value.map((r) => ({ mtr: noAttr(mtransform(dsty, r)) }));
            case "arow":
              return value.map((c2) => ({ mtd: noAttr(mtransform(dsty, c2)) }));
            case "acol":
              return value.map((c2) => mtransform(dsty, c2));
            case "aalignmark":
              return { malignmark: noAttr(null) };
            case "aaligngroup":
              return { maligngroup: noAttr(null) };
            case "matrix":
              value = mtransform(dsty, value);
              str = ":array(" + value.length + "," + value[0].mtr.content.length + ")";
              attrs = getAttrs(value, str);
              return { mtable: withAttrs(attrs, value) };
            case "mrows":
              return value.map((r) => ({ mtr: noAttr(mtransform(dsty, r)) }));
            case "mrow":
              return value.map((c2) => ({ mtd: noAttr(mtransform(dsty, c2)) }));
            case "mcol":
              return mtransform(dsty, value);
            case "nary":
              attrs = getAttrs(value, "n-ary");
              let attrsn = getAttrs(value.naryand);
              value.limits = mtransform(dsty, value.limits);
              value.naryand = mtransform(dsty, value.naryand);
              if (attrsn != {})
                value.naryand.attributes = attrsn;
              return { mrow: withAttrs(attrs, [value.limits, value.naryand]) };
            case "opnary":
              attrs = getAttrs(value, "");
              return { mo: withAttrs(attrs, value) };
            case "phantom":
              attrs = getAttrs(value, "");
              mask = value.mask;
              if (mask) {
                if (mask & 2)
                  attrs.width = 0;
                if (mask & 4)
                  attrs.height = 0;
                if (mask & 8)
                  attrs.depth = 0;
                if (mask & 1)
                  return { mpadded: withAttrs(attrs, mtransform(dsty, value.of)) };
                return { mpadded: withAttrs(attrs, { mphantom: noAttr(mtransform(dsty, value.of)) }) };
              }
              if (value.symbol == "\u2B04" || value.symbol == "\u21F3") {
                if (value.symbol == "\u2B04")
                  attrs.height = attrs.depth = 0;
                else
                  attrs.width = 0;
                return { mpadded: withAttrs(attrs, { mphantom: noAttr(mtransform(dsty, value.of)) }) };
              }
              return { mphantom: withAttrs(attrs, mtransform(dsty, value.of)) };
            case "smash":
              attrs = getAttrs(value, "");
              switch (value.symbol) {
                case "\u2B0D":
                  attrs.depth = attrs.height = 0;
                  break;
                case "\u2B06":
                  attrs.height = 0;
                  break;
                case "\u2B07":
                  attrs.depth = 0;
                  break;
                case "\u2B0C":
                  attrs.width = 0;
                  break;
                default:
                  throw "invalid smash symbol";
              }
              return { mpadded: withAttrs(attrs, mtransform(dsty, value.of)) };
            case "fraction":
              attrs = getAttrs(value, "");
              let ofFrac = value.of.map((e) => mtransform(dsty, dropOutermostParens(e)));
              switch (value.symbol) {
                case "\u2298":
                  attrs.displaystyle = "false";
                // Fall through
                case "/":
                  return { mfrac: withAttrs(attrs, ofFrac) };
                case "\u2044":
                  return { mfrac: withAttrs({ bevelled: true }, ofFrac) };
                case "\u2215":
                  return { mrow: noAttr([ofFrac[0], { mo: noAttr("/") }, ofFrac[1]]) };
              }
              break;
            // (keep eslint happy)
            case "atop":
              attrs = getAttrs(value, "");
              attrs.linethickness = 0;
              let arg0 = value[0].arg;
              let arg1 = value[1].arg;
              let top = mtransform(dsty, dropOutermostParens(value[0]));
              let bottom = mtransform(dsty, dropOutermostParens(value[1]));
              if (arg0) {
                top.mrow.attributes.arg = arg0;
                if (hasSingleMrow(top.mrow.content))
                  top.mrow.content = top.mrow.content[0].mrow.content;
              }
              if (arg1) {
                bottom.mrow.attributes.arg = arg1;
                if (hasSingleMrow(bottom.mrow.content))
                  bottom.mrow.content = bottom.mrow.content[0].mrow.content;
              }
              return { mfrac: withAttrs(attrs, [top, bottom]) };
            case "binom":
              return mtransform(dsty, { bracketed: { intent: value.intent, arg: value.arg, open: "(", close: ")", content: { atop: [value.top, value.bottom] } } });
            case "script":
              attrs = getAttrs(value, "");
              switch (value.type) {
                case "subsup":
                  selanchor1 = value.base.selanchor;
                  value.base = mtransform(dsty, value.base);
                  if (selanchor1) {
                    value.base.mi.attributes.selanchor = selanchor1;
                    delete attrs.selanchor;
                  }
                  if ("low" in value) {
                    value.low = getScriptArg(dsty, value.low);
                  }
                  if ("high" in value) {
                    value.high = getScriptArg(dsty, value.high);
                    if ("low" in value) {
                      return { msubsup: withAttrs(
                        attrs,
                        [value.base, value.low, value.high]
                      ) };
                    }
                    return { msup: withAttrs(attrs, [value.base, value.high]) };
                  }
                  if ("low" in value) {
                    return { msub: withAttrs(attrs, [value.base, value.low]) };
                  }
                  return value.base;
                // No subscript/superscript
                case "pre":
                  ret = [mtransform(dsty, value.base)];
                  if ("low" in value && "high" in value) {
                    ret.push(mtransform(dsty, dropOutermostParens(value.low)));
                    ret.push(mtransform(dsty, dropOutermostParens(value.high)));
                  } else if ("low" in value) {
                    ret.push(mtransform(dsty, dropOutermostParens(value.low)));
                    ret.push({ none: noAttr() });
                  } else if ("high" in value) {
                    ret.push({ none: noAttr() });
                    ret.push(mtransform(dsty, dropOutermostParens(value.high)));
                  }
                  ret.push({ mprescripts: noAttr() });
                  if ("prelow" in value && "prehigh" in value) {
                    ret.push(mtransform(dsty, dropOutermostParens(value.prelow)));
                    ret.push(mtransform(dsty, dropOutermostParens(value.prehigh)));
                  } else if ("prelow" in value) {
                    ret.push(mtransform(dsty, dropOutermostParens(value.prelow)));
                    ret.push({ none: noAttr() });
                  } else if ("prehigh" in value) {
                    ret.push({ none: noAttr() });
                    ret.push(mtransform(dsty, dropOutermostParens(value.prehigh)));
                  } else {
                    throw "neither presubscript nor presuperscript present in prescript";
                  }
                  return { mmultiscripts: noAttr(ret) };
                case "abovebelow":
                  selanchor1 = value.base.selanchor;
                  value.base = mtransform(dsty, dropOutermostParens(value.base));
                  if (selanchor1) {
                    value.base.mi.attributes.selanchor = selanchor1;
                    delete attrs.selanchor;
                  }
                  if ("low" in value) {
                    value.low = getScriptArg(dsty, value.low);
                  }
                  if ("high" in value) {
                    value.high = getScriptArg(dsty, value.high);
                    if ("low" in value) {
                      return { munderover: withAttrs(
                        attrs,
                        [value.base, value.low, value.high]
                      ) };
                    }
                    return { mover: withAttrs(attrs, [value.base, value.high]) };
                  }
                  if ("low" in value)
                    return { munder: withAttrs(attrs, [value.base, value.low]) };
                  return value.base;
                // No limits
                default:
                  throw "invalid or missing script type";
              }
            case "enclosed":
              let symbol = value.symbol;
              attrs = getAttrs(value, "");
              if (symbol == "\u24D3") {
                attrs.displaystyle = true;
                return { mstyle: withAttrs(attrs, mtransform(
                  dsty,
                  dropOutermostParens(value.of)
                )) };
              }
              mask = value.mask;
              attrs.notation = enclosureAttrs(mask, symbol);
              return { menclose: withAttrs(attrs, mtransform(
                dsty,
                dropOutermostParens(value.of)
              )) };
            case "abstractbox":
              let options = abstractBoxOptions(value.mask);
              attrs = { class: options.join(" "), intent: value.intent };
              if (options.includes("nSizeText")) {
                attrs.scriptlevel = 0;
              } else if (options.includes("nSizeScript")) {
                attrs.scriptlevel = 1;
              } else if (options.includes("nSizeScriptScript")) {
                attrs.scriptlevel = 2;
              }
              return { mrow: withAttrs(attrs, mtransform(dsty, value.of)) };
            case "hbrack":
              let base = dropSingletonLists(value.of);
              let expLow, expHigh;
              attrs = getAttrs(value, "");
              let mtag = overBrackets.includes(value.bracket) ? "mover" : "munder";
              if (value.intent)
                attrs.intent = value.intent;
              if (base.script && (base.script.type == "subsup" || base.script.type == "abovebelow")) {
                expLow = base.script.low;
                expHigh = base.script.high;
                let type = base.script.type;
                base = dropOutermostParens(base.script.base);
                let exp;
                if (mtag == "mover") {
                  exp = expHigh;
                  if (expLow != void 0) {
                    base = { script: { base, type, low: expLow } };
                  }
                } else {
                  exp = expLow;
                  if (expHigh != void 0) {
                    base = { script: { base, type, high: expHigh } };
                  }
                }
                if (exp == null) {
                  throw "hbrack bracket type doesn't match script type";
                }
                return { [mtag]: withAttrs(
                  {},
                  [
                    { [mtag]: withAttrs(
                      attrs,
                      [
                        mtransform(dsty, base),
                        { mo: withAttrs({ stretchy: true }, value.bracket) }
                      ]
                    ) },
                    mtransform(dsty, dropOutermostParens(exp))
                  ]
                ) };
              } else {
                return { [mtag]: withAttrs(
                  attrs,
                  [
                    mtransform(dsty, dropOutermostParens(value.of)),
                    { mo: withAttrs({ stretchy: true }, value.bracket) }
                  ]
                ) };
              }
            case "root":
              return { mroot: withAttrs(
                getAttrs(value, ""),
                [
                  mtransform(dsty, dropOutermostParens(value.of)),
                  mtransform(dsty, value.degree)
                ]
              ) };
            case "sqrt":
              val = mtransform(dsty, dropOutermostParens(value));
              attrs = getAttrs(value, "");
              return { msqrt: withAttrs(attrs, val) };
            case "function":
              let selanchorSave = selanchor;
              let selfocusSave = selfocus;
              attrs = getAttrs(value, ":function");
              if (selfocusSave && selfocusSave[0] == "-") {
                delete attrs.selanchor;
                delete attrs.selfocus;
                selanchor = selanchorSave;
                selfocus = selfocusSave;
              }
              val = mtransform(dsty, value.f);
              return { mrow: withAttrs(
                attrs,
                [
                  val,
                  { mo: noAttr("\u2061") },
                  mtransform(dsty, value.of)
                ]
              ) };
            case "text":
              attrs = getAttrs(value, "");
              if (value.length == 1 && (isAsciiAlphabetic(value) || isLcGreek(value))) {
                attrs.mathvariant = "normal";
                return { mi: withAttrs(attrs, value) };
              }
              return { mtext: withAttrs(attrs, value.split(" ").join("\xA0")) };
            case "sizeoverride":
              switch (value.size) {
                case "A":
                  return { mstyle: withAttrs({ fontsize: fontSize(1) }, mtransform(dsty, value.of)) };
                case "B":
                  return { mstyle: withAttrs({ fontsize: fontSize(2) }, mtransform(dsty, value.of)) };
                case "C":
                  return { mstyle: withAttrs({ fontsize: fontSize(-1) }, mtransform(dsty, value.of)) };
                case "D":
                  return { mstyle: withAttrs({ fontsize: fontSize(-2) }, mtransform(dsty, value.of)) };
              }
              break;
            case "colored":
              attrs = getAttrs(value.of, "");
              attrs.mathcolor = value.color;
              value.of = mtransform(dsty, value.of);
              if (value.of.mo)
                return { mo: withAttrs(attrs, value.of.mo.content) };
              return { mstyle: withAttrs(attrs, value.of) };
            case "bgcolored":
              attrs = getAttrs(value.of, "");
              attrs.mathbackground = value.color;
              return { mstyle: withAttrs(attrs, mtransform(dsty, value.of)) };
            case "comment":
              return { "\u2422": noAttr() };
            case "tt":
              return { mstyle: withAttrs({ fontfamily: "monospace" }, { mtext: noAttr(value.split(" ").join("\xA0")) }) };
            case "primed":
              attrs = getAttrs(value, "");
              return { msup: withAttrs(attrs, [
                mtransform(dsty, value.base),
                { mo: noAttr(processPrimes(value.primes)) }
              ]) };
            case "factorial":
              attrs = getAttrs(value, "");
              return { mrow: withAttrs(attrs, [mtransform(dsty, value), { mo: noAttr("!") }]) };
            case "atoms":
              attrs = getAttrs(value, "");
              if (value.funct != void 0)
                return { mi: withAttrs(attrs, value.chars) };
              let n = value.length;
              let mis = [];
              if (n == void 0) {
                str = value.chars;
                n = 1;
              } else {
                str = value[0].chars;
              }
              for (let i = 0; i < n; ) {
                if (str == void 0 || str[0] == "\u2132" || isFunctionName(str)) {
                  let val2 = mtransform(dsty, Array.isArray(value) ? value[i] : value);
                  if (attrs.intent || attrs.arg)
                    mis.push({ mrow: withAttrs(attrs, val2) });
                  else
                    mis.push(val2);
                } else {
                  if (n == 3 && value[1].spaces && str[0] == "\u2146" && value[0].chars) {
                    str = value[0].chars + "\u2009" + str;
                  }
                  let cch = str.length;
                  if (cch > 2 || cch == 2 && str.codePointAt(0) < 65535) {
                    let cchCh = 1;
                    for (let j = 0; j < cch; j += cchCh) {
                      cchCh = cch >= 2 && str.codePointAt(j) > 65535 ? 2 : 1;
                      if (isDoubleStruck(str[j])) {
                        if (j && str[j] == "\u2146" && str[j - 1] != "\u2009") {
                          mis.push({ mi: noAttr("\u2009") });
                        }
                        let ch = doublestruckChar(str[j]);
                        let attrsDoublestruck = getAttrsDoublestruck(ch, str[j]);
                        let intentD = attrsDoublestruck.intent;
                        attrsDoublestruck = __spreadValues(__spreadValues({}, attrsDoublestruck), attrs);
                        if (str[j] == "\u2145")
                          attrsDoublestruck.intent = intentD;
                        mis.push({ mi: withAttrs(attrsDoublestruck, ch) });
                      } else if ("-\u2212,+".includes(str[j])) {
                        if (isAsciiDigit(str[j + 1])) {
                          mis.push({ mn: noAttr(str.substring(j)) });
                          break;
                        }
                        mis.push({ mo: noAttr(str[j]) });
                      } else {
                        if (inRange("\uFE00", str[j + cchCh], "\uFE0F"))
                          cchCh++;
                        mis.push({ mi: noAttr(str.substring(j, j + cchCh)) });
                      }
                    }
                  } else {
                    if (str >= "\u2145" && str <= "\u2149") {
                      let ch = doublestruckChar(str);
                      let attrsDoublestruck = getAttrsDoublestruck(ch, str);
                      attrsDoublestruck = __spreadValues(__spreadValues({}, attrsDoublestruck), attrs);
                      mis.push({ mi: withAttrs(attrsDoublestruck, ch) });
                    } else if (str == "\u22BA" && value.intent == "transpose") {
                      let ch = transposeChar();
                      if (ch == "\u22A4" || ch == "\u22BA") {
                        mis.push({ mo: withAttrs(attrs, ch) });
                      } else {
                        if (ch == "T" || ch == "t")
                          attrs.mathvariant = "normal";
                        mis.push({ mi: withAttrs(attrs, ch) });
                      }
                    } else {
                      let val2 = mtransform(dsty, Array.isArray(value) ? value[i] : value);
                      if (attrs.selanchor)
                        val2.mi.attributes.selanchor = attrs.selanchor;
                      if (attrs.selfocus)
                        val2.mi.attributes.selfocus = attrs.selfocus;
                      if (attrs.arg)
                        val2.mi.attributes.arg = attrs.arg;
                      if (attrs.intent)
                        val2.mi.attributes.intent = attrs.intent;
                      mis.push(val2);
                    }
                  }
                }
                i++;
                if (i >= n)
                  break;
                str = value[i].chars;
              }
              if (mis.length > 1)
                return { mrow: withAttrs(attrs, mis) };
              return mis[0];
            case "chars":
              if (value.length > 1)
                return { mi: noAttr(value) };
              if (value[0] >= "\u0391" && value[0] <= "\u03A9")
                return { mi: withAttrs({ mathvariant: "normal" }, value) };
              return { mi: noAttr(italicizeCharacters(value)) };
            case "diacriticized":
              let notation = "";
              ret = mtransform(dsty, value.base);
              for (let d of value.diacritics) {
                switch (d) {
                  case "\u0305":
                    notation = "top";
                    break;
                  case "\u0332":
                    notation = "bottom";
                    break;
                  case "\u20E0":
                    ret = { menclose: withAttrs({ notation: "downdiagonalstrike" }, ret) };
                  // Fall through to enclosing circle
                  case "\u20DD":
                    notation = "circle";
                    break;
                  case "\u20DE":
                    notation = "box";
                    break;
                  default:
                    let tag2 = diacriticPosition(d) == -1 ? "munder" : "mover";
                    d = "&#x" + d.codePointAt(0).toString(16) + ";";
                    ret = { [tag2]: withAttrs({ accent: true }, [ret, { mo: noAttr(d) }]) };
                    continue;
                }
                ret = { menclose: withAttrs({ notation }, ret) };
              }
              return ret;
            case "spaces":
              return mtransform(dsty, value);
            case "space":
              if (typeof value == "number") {
                return { mspace: withAttrs({ width: spaceWidths[value] }, null) };
              } else if (value == "digit") {
                return { mo: noAttr("\u2007") };
              } else if (value == "space") {
                return { mo: noAttr("\xA0") };
              } else {
                throw "incorrect space";
              }
            case "number":
              if (dsty & 2 && isAsciiDigit(value))
                value = indicDigits[value];
              return { mn: withAttrs(getAttrs(value, ""), value) };
            case "bracketed":
              let content;
              let defaultIntent = ":fenced";
              let miContent;
              let separator = "";
              if (value.content.separated) {
                separator = value.content.separated.separator;
                value.content = value.content.separated.of;
              }
              if (value.open == "|" && value.close == "|") {
                content = mtransform(dsty, dropOutermostParens(value.content));
                defaultIntent = "absolute-value($a)";
                if (content.mrow && Array.isArray(content.mrow.content)) {
                  let c2 = content.mrow;
                  if (c2.content.length == 1) {
                    c2 = c2.content[0];
                    if (c2.mtable) {
                      defaultIntent = "determinant($a)";
                      c2 = c2.mtable;
                    } else if (c2.mfrac) {
                      c2 = c2.mfrac;
                    } else if (c2.mrow) {
                      c2 = c2.mrow;
                      if (c2.content.length == 1) {
                        if (c2.content[0].mi) {
                          miContent = c2.content[0].mi.content;
                          defaultIntent = "absolute-value(" + miContent + ")";
                        } else if (c2.content[0].mtext) {
                          c2 = c2.content[0].mtext;
                        }
                      }
                    }
                  }
                  if (!miContent)
                    c2.attributes = { arg: "a" };
                }
              } else if (separator == "") {
                if (value.open == "{" && !value.close)
                  value.close = "\u200B";
                content = mtransform(dsty, value.content);
              } else {
                content = mtransform(dsty, value.content).mrow.content;
                content = content.map((e) => [e]).reduce((acc, v2) => acc.concat({ mo: noAttr(separator) }, v2));
                content = { mrow: noAttr(content) };
              }
              if (useMfenced == 1) {
                attrs = getAttrs(value, defaultIntent);
                if (attrs.intent)
                  attrs.intent = checkCardinalityIntent(attrs.intent, miContent);
                if (typeof value.open === "string" && value.open != "(")
                  attrs.open = value.open;
                if (typeof value.close === "string" && value.close != ")")
                  attrs.close = value.close;
                return [{ mfenced: withAttrs(attrs, content) }];
              }
              ret = [];
              if (dsty & 2) {
                let val2 = value.open;
                value.open = value.close;
                value.close = val2;
              }
              if (typeof value.open === "string") {
                ret.push({ mo: noAttr(value.open) });
              } else {
                let openSize = fontSize(value.open.size);
                ret.push({ mo: withAttrs({ minsize: openSize, maxsize: openSize }, value.open.bracket) });
              }
              ret.push(content);
              if (typeof value.close === "string") {
                ret.push({ mo: noAttr(value.close) });
              } else {
                let closeSize = fontSize(value.close.size);
                ret.push({ mo: withAttrs({ minsize: closeSize, maxsize: closeSize }, value.close.bracket) });
              }
              attrs = getAttrs(value, defaultIntent);
              if (attrs.intent)
                attrs.intent = checkCardinalityIntent(attrs.intent, miContent);
              return [{ mrow: withAttrs(attrs, ret) }];
            case "intend":
              if (value.symbol == "\u24B6")
                selanchor = value.value;
              else if (value.symbol == "\u24BB")
                selfocus = value.value;
              return value.op ? { mo: withAttrs(getAttrs(value, ""), value.op) } : "";
            default:
              return value;
          }
        }
        function a(ast) {
          return v(ast)["attributes"];
        }
        function c(ast) {
          return v(ast)["content"];
        }
        function tag(tagname, attribs, ...vals) {
          let attributes = "";
          if (Object.keys(attribs).length) {
            attributes = " " + Object.keys(attribs).map((key) => {
              let value = attribs[key];
              return `${key}="${value}"`;
            }).join(" ");
          }
          if (vals.length == 1 && vals[0] == null) {
            return `<${tagname}${attributes} />`;
          }
          let values = vals.reduce((a2, b) => `${a2} ${b}`);
          return `<${tagname}${attributes}>${values}</${tagname}>`;
        }
        function promoteAttributelessMrowChildren(value) {
          for (let j = 0; j < value.length; j++) {
            let node = value[j];
            if (node.mrow) {
              let attrs = a(node);
              if (!Object.keys(attrs).length) {
                let c2 = node.mrow.content.length;
                let arr = value.splice(j, 1);
                let jT = -2;
                for (let i = 0; i < c2; i++) {
                  let nodeG = arr[0].mrow.content[i];
                  value.splice(j++, 0, nodeG);
                  if (jT == -2 && nodeG.mrow) {
                    attrs = a(nodeG);
                    if (!Object.keys(attrs).length)
                      jT = j - 1;
                  }
                }
                j--;
                if (jT != -2)
                  j = jT - 1;
              }
            }
          }
        }
        function pretty(mast) {
          if (Array.isArray(mast)) {
            let ret = "";
            for (let i2 = 0; i2 < mast.length; i2++)
              ret += pretty(mast[i2]);
            return ret;
          }
          if (typeof mast !== "object") {
            return mast;
          }
          let key = k(mast);
          let attributes = a(mast);
          let value = c(mast);
          let arg, i;
          switch (key) {
            case "mrow":
              if (Array.isArray(value) && value.length == 1 && !attributes.arg) {
                return pretty({ mrow: { attributes, content: value[0] } });
              }
              if (Array.isArray(value) && (!attributes.intent || attributes.intent != ":fenced")) {
                promoteAttributelessMrowChildren(value);
              } else if (!Object.keys(attributes).length) {
                return pretty(value);
              }
              return tag(key, attributes, pretty(value));
            case "math":
            case "menclose":
            case "merror":
            case "mphantom":
            case "mpadded":
            case "msqrt":
            case "mscarry":
            case "mstyle":
            case "mtd":
              if (Array.isArray(value)) {
                promoteAttributelessMrowChildren(value);
                return tag(key, attributes, pretty(value));
              }
              arg = pretty(value);
              i = 0;
              if (arg && arg.startsWith("<mrow") && arg.endsWith("</mrow>")) {
                if (arg.startsWith('<mrow selanchor="0"')) {
                  i = 20;
                } else if (arg[5] == ">") {
                  i = 6;
                }
              }
              if (i) {
                arg = arg.substring(i, arg.length - 7);
                if (i == 20) {
                  i = arg.indexOf(">");
                  arg = arg.substring(0, i) + ' selanchor="0"' + arg.substring(i);
                }
              }
              return tag(key, attributes, arg);
            case "mover":
            case "msub":
            case "msubsup":
            case "msup":
            case "munder":
            case "munderover":
            case "mfenced":
            case "mfrac":
            case "mroot":
            case "mtr":
            case "mlabeledtr":
            case "mtable":
            case "mmultiscripts":
            case "mprescripts":
            case "none":
              return tag(key, attributes, pretty(value));
            case "mi":
              if (value[0] == "\uD83B") {
                attributes.style = "font-family:XITS Math";
              } else {
                let cp = value.codePointAt(0);
                if (cp >= 119964 && cp <= 120067 && value[2] || letterLikeSymbols[value[0]] && letterLikeSymbols[value[0]][0] == 3) {
                  let vs = value[value.length - 1];
                  if (vs == "\uFE00" || vs == "\uFE01") {
                    attributes.style = "font-family:STIX Two Math; font-feature-settings: " + (vs == "\uFE01" ? "'ss01'" : "'ss00'") + " 1";
                  }
                }
              }
            // falls through
            case "mn":
            case "mo":
            case "mtext":
            case "mspace":
              return tag(key, attributes, value);
            case "maligngroup":
            case "malignmark":
              if (useMfenced == 1)
                return tag(key, attributes, value);
              return key == "maligngroup" ? `</mtd><mtd style='padding-left:0;text-align:right;float:right;display:math'>` : `</mtd><mtd style='padding-left:0;text-align:left;vertical-align:middle'>`;
            case "\u2422":
              return "";
            default:
              return value;
          }
        }
        function unary(node, op) {
          let cNode = node.childElementCount;
          let ret = nary(node, "", cNode);
          if (!op) {
            ret = removeOuterParens(ret);
          } else if (cNode > 1 || cNode == 1 && node.firstElementChild.nodeName == "mfrac") {
            ret = "(" + ret + ")";
          }
          return op + ret;
        }
        function binary(node, op) {
          let ret = dump(node.firstElementChild);
          let retd = dump(node.lastElementChild);
          if (op == "^" && node.lastElementChild.nodeName == "msub" || op == "_" && node.lastElementChild.nodeName == "msup") {
            return ret + op + "(" + retd + ")";
          }
          if (isMathMLObject(node) && node.childElementCount) {
            let attr = node.lastElementChild.getAttribute("intent");
            if (attr == ":fenced" && retd[0] == "(" && retd[retd.length - 1] == ")")
              retd = "(" + retd + ")";
            if (node.nodeName == "mfrac") {
              attr = node.firstElementChild.getAttribute("intent");
              if (attr == ":fenced" && ret[0] == "(" && ret[ret.length - 1] == ")")
                ret = "(" + ret + ")";
            }
          }
          if (op == "\u2298") {
            let ch = getUnicodeFraction(ret, retd);
            if (ch)
              return ch;
          }
          if (op == "/" && (ret.endsWith("^\u2217 )") || ret.endsWith("^\u2020 )"))) {
            ret = ret.substring(1, ret.length - 2);
          }
          ret += op + retd;
          if (op)
            ret += " ";
          return ret;
        }
        function ternary(node, op1, op2) {
          let ret = [dump(node.children[1]), dump(node.children[2])];
          if (node.nodeName == "msubsup" || node.nodeName == "munderover") {
            for (let i = 0; i < 2; i++) {
              let attr = node.children[i + 1].getAttribute("intent");
              if (attr == ":fenced" && ret[i][0] == "(" && ret[i][ret[i].length - 1] == ")")
                ret[i] = "(" + ret[i] + ")";
            }
          }
          return dump(node.firstElementChild) + op1 + ret[0] + op2 + ret[1] + " ";
        }
        function nary(node, op, cNode) {
          let ret = "";
          for (let i = 0; i < cNode; i++) {
            ret += dump(node.children[i]);
            if (i < cNode - 1)
              ret += op;
          }
          return ret;
        }
        function checkSelAttr(value, op) {
          let attr = op == "\u24B6" ? "selanchor" : "selfocus";
          let selattr = value.getAttribute(attr);
          if (!selattr)
            return "";
          if (selattr == "0")
            selattr = "";
          return op + "(" + selattr + ")";
        }
        function getSelectionCodes(value) {
          return ksi ? checkSelAttr(value, "\u24B6") + checkSelAttr(value, "\u24BB") : "";
        }
        function isDigitArg(node) {
          if (!node || !node.lastElementChild)
            return false;
          return node.lastElementChild.nodeName == "mn" && node.children[1] && isAsciiDigit(node.children[1].textContent);
        }
        function dump(value, noAddParens) {
          if (!value)
            return "";
          let cNode = value.childElementCount ? value.childElementCount : 1;
          let intent = value.getAttribute("intent");
          let nodeLEC;
          let op;
          let ret = "";
          let symbol;
          let val;
          switch (value.localName) {
            case "mtable":
              symbol = "\u25A0";
              if (intent == ":equations") {
                symbol = "\u2588";
              } else if (value.parentElement.hasAttribute("intent")) {
                intent = value.parentElement.getAttribute("intent");
                for (const [key, val2] of Object.entries(matrixIntents)) {
                  if (val2 == intent) {
                    symbol = key;
                    break;
                  }
                }
              } else if (intent == ":math-paragraph") {
                for (let i = 0; i < cNode; i++) {
                  let node = value.children[i];
                  if (node.nodeName == "mlabeledtr" || node.firstElementChild.getAttribute("intent") == ":equation-label") {
                    let text = node.firstElementChild.textContent;
                    if (node.childElementCount == 3)
                      ret += dump(node.children[1]) + "&";
                    ret += dump(node.lastElementChild) + "#" + text;
                  } else {
                    ret += dump(node);
                  }
                  if (i < cNode - 1)
                    ret += "\n";
                }
                break;
              } else if (cNode == 1 && hasEqLabel(value)) {
                let eqno = value.firstElementChild.firstElementChild.firstElementChild.textContent;
                return dump(value.firstElementChild.lastElementChild) + "#" + eqno;
              }
              ret = symbol + "(" + nary(value, "@", cNode) + ")";
              break;
            case "mtr":
              ret = nary(value, "&", cNode);
              if (ret[0] == "&")
                ret = ret.substring(1);
              break;
            case "mtd":
              if (intent == ":no-equation-label")
                return "";
              ret = nary(value, "", cNode);
              if (ret[0] == "&")
                ret = ret.substring(1);
              break;
            case "maligngroup":
            case "malignmark":
              ret = "&";
              break;
            case "menclose":
              let notation = value.getAttribute("notation");
              if (notation) {
                for (const [key, val2] of Object.entries(symbolClasses)) {
                  if (val2 == notation) {
                    ret = unary(value, key);
                    break;
                  }
                }
                if (ret)
                  break;
                let mask2 = 0;
                while (notation) {
                  let attr = notation.match(/[a-z]+/)[0];
                  notation = notation.substring(attr.length + 1);
                  for (const [key, val2] of Object.entries(maskClasses)) {
                    if (val2 == attr)
                      mask2 += Number(key);
                  }
                }
                if (mask2) {
                  ret = unary(value, "");
                  ret = "\u25AD(" + (mask2 ^ 15) + "&" + ret + ")";
                  break;
                }
              }
              ret = unary(value, "\u25AD");
              break;
            case "mphantom":
              ret = unary(value, "\u27E1");
              break;
            case "mpadded":
              op = "";
              let mask = 0;
              if (value.getAttribute("width") === "0")
                mask = 2;
              if (value.getAttribute("height") === "0")
                mask |= 4;
              if (value.getAttribute("depth") === "0")
                mask |= 8;
              if (value.firstElementChild && value.firstElementChild.nodeName == "mphantom") {
                if (mask == 2)
                  op = "\u21F3";
                else if (mask == 12)
                  op = "\u2B04";
                ret = dump(value.firstElementChild).substring(1);
                ret = op ? op + ret : "\u27E1(" + mask + "&" + removeOuterParens(ret) + ")";
                break;
              }
              const opsShow = { 2: "\u2B0C", 4: "\u2B06", 8: "\u2B07", 12: "\u2B0D" };
              op = opsShow[mask];
              mask |= 1;
              if (op) {
                ret = unary(value, op);
              } else {
                ret = removeOuterParens(nary(value, "", cNode));
                ret = "\u27E1(" + mask + "&" + ret + ")";
              }
              break;
            case "mstyle":
              ret = nary(value, "", cNode);
              val = value.getAttribute("mathcolor");
              if (val)
                ret = "\u270E(" + val + "&" + ret + ")";
              val = value.getAttribute("mathbackground");
              if (val)
                ret = "\u2601(" + val + "&" + ret + ")";
              break;
            case "msqrt":
              ret = unary(value, "\u221A");
              break;
            case "mroot":
              ret = "\u221A(" + dump(value.lastElementChild, true) + "&" + dump(value.firstElementChild, true) + ")";
              break;
            case "mfrac":
              op = "/";
              val = value.getAttribute("displaystyle");
              if (val === "false")
                op = "\u2298";
              val = value.getAttribute("linethickness");
              if (val == "0" || val == "0.0pt") {
                op = "\xA6";
                if (value.parentElement.hasAttribute("intent") && value.parentElement.getAttribute("intent").startsWith("binomial-coefficient") || value.parentElement.firstElementChild.hasAttribute("title") && value.parentElement.firstElementChild.getAttribute("title") == "binomial coefficient")
                  op = "\u249E";
              }
              ret = binary(value, op);
              if (value.parentElement.getAttribute("intent") == ":function") {
                ret = "\u3016" + ret + "\u3017";
              } else if (value.previousElementSibling && value.previousElementSibling.nodeName != "mo") {
                ret = " " + ret;
              }
              break;
            case "msup":
              nodeLEC = value.lastElementChild;
              if (isDigitArg(value) && !getSelectionCodes(nodeLEC)) {
                ret = dump(value.firstElementChild) + digitSuperscripts[nodeLEC.textContent];
                break;
              }
              op = "^";
              if (nodeLEC && isPrime(nodeLEC.textContent))
                op = "";
              ret = binary(value, op);
              if (nodeLEC && nodeLEC.getAttribute("intent") == "transpose") {
                let cRet = ret.length;
                let code = codeAt(ret, cRet - 2);
                if (code != 8890) {
                  if (code > 56320)
                    cRet--;
                  ret = ret.substring(0, cRet - 2) + "\u22BA";
                }
              }
              break;
            case "mover":
              if (overBrackets.includes(value.lastElementChild.textContent)) {
                ret = dump(value.lastElementChild) + dump(value.firstElementChild);
                break;
              }
              op = value.hasAttribute("accent") ? "" : "\u2534";
              ret = binary(value, op);
              break;
            case "munder":
              if (underBrackets.includes(value.lastElementChild.textContent)) {
                ret = dump(value.lastElementChild) + dump(value.firstElementChild);
                break;
              }
              op = value.hasAttribute("accentunder") ? "" : "\u252C";
              if (value.firstElementChild.innerHTML == "lim")
                op = "_";
              ret = binary(value, op);
              break;
            case "msub":
              nodeLEC = value.lastElementChild;
              if (isDigitArg(value) && !getSelectionCodes(nodeLEC)) {
                ret = dump(value.firstElementChild) + digitSubscripts[nodeLEC.textContent];
                break;
              }
              ret = binary(value, "_");
              break;
            case "munderover":
              intent = value.parentElement.getAttribute("intent");
              if (!intent || !intent.startsWith(":nary")) {
                ret = ternary(value, "\u252C", "\u2534");
                break;
              }
            // Fall through to msubsup
            case "msubsup":
              nodeLEC = value.lastElementChild;
              if (nodeLEC && !getSelectionCodes(value.children[1]) && !getSelectionCodes(nodeLEC)) {
                if (isDigitArg(value)) {
                  ret = dump(value.firstElementChild) + digitSubscripts[value.children[1].textContent];
                  if (isAsciiDigit(nodeLEC.textContent)) {
                    ret += digitSuperscripts[nodeLEC.textContent];
                    break;
                  }
                  ret += "^" + dump(nodeLEC);
                  break;
                }
                if (isPrime(nodeLEC.textContent) && value.children[1].childElementCount < 2) {
                  ret = dump(value.firstElementChild) + nodeLEC.textContent;
                  if (isAsciiDigit(value.children[1].textContent))
                    ret += digitSubscripts[value.children[1].textContent];
                  else
                    ret += "_" + dump(value.children[1]);
                  break;
                }
              }
              ret = ternary(value, "_", "^");
              break;
            case "mmultiscripts":
              ret = "";
              if (value.children[3].nodeName == "mprescripts") {
                if (value.children[4].nodeName != "none")
                  ret = "_" + dump(value.children[4]);
                if (value.children[5].nodeName != "none")
                  ret += "^" + dump(value.children[5]);
                if (ret)
                  ret += " ";
              }
              ret += dump(value.children[0]);
              if (value.children[1].nodeName != "none")
                ret += "_" + dump(value.children[1]);
              if (value.children[2].nodeName != "none")
                ret += "^" + dump(value.children[2]);
              break;
            case "mfenced":
              let [opClose, opOpen, opSeparators] = getFencedOps(value);
              let cSep = opSeparators.length;
              ret = opOpen;
              for (let i = 0; i < cNode; i++) {
                ret += dump(value.children[i]);
                if (i < cNode - 1)
                  ret += i < cSep - 1 ? opSeparators[i] : opSeparators[cSep - 1];
              }
              ret += opClose;
              break;
            case "mo":
              val = value.innerHTML;
              if (val == "\u200B" && value.parentElement.getAttribute("intent") == ":cases")
                return "";
              if (intent == ":text") {
                ret = "\\" + val;
                break;
              }
              if (val == "&fa;") {
                ret = "\u2061";
                break;
              }
              if (val == "&nbsp;") {
                ret = "\xA0";
                break;
              }
              if (val == "&lt;") {
                ret = "<";
                break;
              }
              if (val == "&gt;") {
                ret = ">";
                break;
              }
              if (val == "&amp;") {
                ret = "&";
                break;
              }
              if (val == "/" && !autoBuildUp) {
                ret = "\\/";
                break;
              }
              if (val == "\u202F" && autoBuildUp) {
                ret = " ";
                break;
              }
              if (val == "|") {
                ret = val;
                let node = value.parentElement.parentElement;
                if (node.getAttribute("intent") == ":fenced" && node.firstElementChild.textContent == "\u27E8" && node.lastElementChild.textContent == "\u27E9") {
                  ret = "\u2502";
                }
                break;
              }
              if (val.startsWith("&#") && val.endsWith(";")) {
                ret = value.innerHTML.substring(2, val.length - 1);
                if (ret[0] == "x")
                  ret = "0" + ret;
                ret = String.fromCodePoint(ret);
                break;
              }
              if (value.hasAttribute("title")) {
                switch (value.getAttribute("title")) {
                  case "differential":
                  case "derivative":
                    ret = "\u2146";
                    break;
                  case "binomial coefficient":
                    val = "";
                }
              }
              if (!ret)
                ret = val;
              break;
            case "mi":
              if (isDoubleStruck(intent)) {
                ret = intent;
                break;
              }
              if (value.innerHTML.length == 1) {
                let c2 = value.innerHTML;
                if (!value.hasAttribute("mathvariant")) {
                  ret = italicizeCharacter(c2);
                  break;
                }
                let mathstyle = mathvariants[value.getAttribute("mathvariant")];
                if (mathstyle == "mup") {
                  if (value.hasAttribute("title")) {
                    switch (value.getAttribute("title")) {
                      case "base of natural logarithm":
                        ret = "\u2147";
                        break;
                      case "imaginary unit":
                        ret = "\u2148";
                        break;
                    }
                    if (ret)
                      break;
                  }
                  if (c2 != "\u221E" && c2 != "\u22EF" && !inRange("\u0391", c2, "\u03A9")) {
                    ret = '"' + c2 + '"';
                    break;
                  }
                } else if (mathstyle) {
                  ret = getMathAlphanumeric(c2, mathstyle);
                  break;
                }
              }
            // else fall through
            case "mn":
              ret = value.textContent;
              break;
            case "mtext":
              ret = value.textContent.replace(/\"/g, '\\"');
              ret = '"' + ret + '"';
              break;
            case "mspace":
              let width = value.getAttribute("width");
              if (width) {
                for (let i = 0; i < spaceWidths.length; i++) {
                  if (width == spaceWidths[i]) {
                    ret = uniSpaces[i];
                    break;
                  }
                }
              }
              break;
          }
          let selcode = getSelectionCodes(value);
          if (ret) {
            if (!selcode)
              return ret;
            const needPreSpace = [
              "mfrac",
              "mover",
              "msub",
              "msubsup",
              "msup",
              "munder",
              "munderover"
            ];
            if (needPreSpace.includes(value.nodeName)) {
              selcode += " ";
            }
            return selcode + ret;
          }
          for (let i = 0; i < cNode; i++) {
            let node = value.children[i];
            ret += checkSpace(i, node, ret);
            let val2 = dump(node, false, i);
            if (i == cNode - 1 && intent && intent.startsWith(":nary") && node.nodeName == "mrow" && needBeginEnd(node)) {
              val2 = "\u3016" + val2 + "\u3017";
            }
            ret += val2;
          }
          if (selcode) {
            if (value.localName == "math" && selcode.length == 4 && selcode[2] == value.childElementCount) {
              ret = ret + " \u24B6()";
            } else {
              if (cNode > 1)
                selcode += " ";
              ret = selcode + ret;
            }
          }
          let mrowIntent = value.nodeName == "mrow" && value.hasAttribute("intent") ? value.getAttribute("intent") : "";
          if (mrowIntent) {
            if (mrowIntent == ":cases")
              return "\u24B8" + ret.substring(2);
            if (mrowIntent == ":fenced" && value.childElementCount && !value.lastElementChild.textContent) {
              return !value.firstElementChild.textContent ? "\u3016" + ret + "\u3017" : ret + "\u2524";
            }
            if (mrowIntent.startsWith("cardinality")) {
              ret = ret.substring(1, ret.length - 1);
              return needParens(ret) ? "\u24D2(" + ret + ")" : "\u24D2" + ret + " ";
            }
            if (mrowIntent.startsWith("binomial-coefficient") || mrowIntent.endsWith("matrix") || mrowIntent.endsWith("determinant")) {
              let i = ret.length - 1;
              if (ret[0] == "|")
                return ret.substring(1, i);
              if (ret[0] == "(" && ret[i] == ")")
                return ret.substring(1, i);
              let binomial;
              let cParen = 0;
              let iOpen = -1;
              for (i = 0; i < ret.length; i++) {
                switch (ret[i]) {
                  case "(":
                    cParen++;
                    iOpen = i;
                    break;
                  case ")":
                    cParen--;
                    if (!cParen && binomial && iOpen >= 0)
                      return ret.substring(0, iOpen) + ret.substring(iOpen + 1, i) + ret.substring(i + 1);
                    iOpen = -1;
                    break;
                  case "\u249E":
                    binomial = true;
                    break;
                }
              }
              return ret;
            }
            if (mrowIntent == ":function" && value.previousElementSibling && value.firstElementChild && // (in case empty)
            value.firstElementChild.nodeName == "mi" && value.firstElementChild.textContent < "\u2100" && value.previousElementSibling.nodeName == "mi") {
              return " " + ret;
            }
          }
          if (value.firstElementChild && value.firstElementChild.nodeName == "mo" && !autoBuildUp && isOpenDelimiter(value.firstElementChild.textContent)) {
            if (value.lastElementChild.nodeName != "mo" || !value.lastElementChild.textContent)
              ret += "\u2524";
          }
          if (cNode > 1 && value.nodeName != "math" && !noAddParens && (!mrowIntent || mrowIntent != ":fenced") && isMathMLObject(value.parentElement, true) && needParens(ret)) {
            ret = "(" + ret + ")";
          }
          return ret;
        }
        function MathMLtoUnicodeMath(mathML, keepSelInfo) {
          const doc = getMathMLDOM(mathML);
          return getUnicodeMath(doc.firstElementChild, keepSelInfo);
        }
        function getUnicodeMath(doc, keepSelInfo, noAddParens) {
          ksi = keepSelInfo;
          let unicodeMath = dump(doc, noAddParens);
          for (let i = 0; ; i++) {
            i = unicodeMath.indexOf(" ", i);
            if (i < 0)
              break;
            if (i == unicodeMath.length - 1) {
              unicodeMath = unicodeMath.substring(0, i);
              break;
            }
            if ("=+\u2212/ )]}\u3017".includes(unicodeMath[i + 1])) {
              let j = 1;
              if (unicodeMath[i + 1] == " " && i < unicodeMath.length - 2 && "=+\u2212/)]}".includes(unicodeMath[i + 2])) {
                j = 2;
              }
              unicodeMath = unicodeMath.substring(0, i) + unicodeMath.substring(i + j);
            }
          }
          return unicodeMath;
        }
        function unicodemathml2(unicodemath, displaystyle) {
          if (!ummlConfig)
            ummlConfig = defaultConfiguration;
          emitDefaultIntents = ummlConfig.defaultIntents;
          debugGroup(unicodemath);
          selanchor = selfocus = null;
          let k2 = unicodemath.length;
          if (unicodemath[0] == " " || unicodemath[k2 - 1] == " ") {
            unicodemath = unicodemath.trim();
            k2 = unicodemath.length;
          }
          if (isMathML(unicodemath)) {
            if (unicodemath.startsWith("<mml:math") || unicodemath.startsWith("<m:math"))
              unicodemath = removeMmlPrefixes(unicodemath);
            return { mathml: unicodemath, details: {} };
          }
          fTeX = false;
          if (unicodemath[0] == "$" || unicodemath.startsWith("\\[") || unicodemath.startsWith("\\(")) {
            let j = 2;
            displaystyle = 1;
            fTeX = true;
            if (unicodemath[0] == "$") {
              if (unicodemath[1] != "$") {
                j = 1;
                displaystyle = 0;
              }
              if (unicodemath[k2 - 1] == "$")
                k2--;
              if (unicodemath[k2 - 1] == "$")
                k2--;
            } else {
              if (unicodemath[1] == "(")
                displaystyle = 0;
              if (unicodemath.endsWith("\\]") || unicodemath.endsWith("\\)"))
                k2 -= 2;
            }
            unicodemath = TeX2UnicodeMath(unicodemath.substring(j, k2));
            if (unicodemath[0] == "\u24D3" && getNonBlankChar(unicodemath, 1) != "{") {
              displaystyle = 1;
              unicodemath = unicodemath.substring(1);
            }
            if (!testing)
              console.log("unicodemath = " + unicodemath);
          }
          let uast;
          let t1s = performance.now();
          try {
            uast = parse(unicodemath);
          } catch (error) {
            uast = { unicodemath: { content: [{ expr: [{ colored: { color: "#F00", of: { text: unicodemath } } }] }], eqnumber: null } };
            autoBuildUp = false;
            if (!testing)
              console.log(unicodemath + " parse error: " + error.name);
          }
          let jsonParse;
          let puast;
          let mast;
          try {
            jsonParse = JSON.stringify(uast, void 0);
            let t1e = performance.now();
            debugLog(uast);
            let dsty = { display: displaystyle, intent: "" };
            let t2s = performance.now();
            puast = preprocess(dsty, uast);
            let t2e = performance.now();
            debugLog(puast);
            let t3s = performance.now();
            dsty = displaystyle ? 1 : 0;
            if (unicodemath.indexOf("\uD83B") != -1)
              dsty |= 2;
            mast = mtransform(dsty, puast);
            if (selanchor && mast.math) {
              mast.math.attributes.selanchor = "1";
              selanchor = "";
            }
            let t3e = performance.now();
            debugLog(mast);
            let t4s = performance.now();
            let mathml = pretty(mast);
            let t4e = performance.now();
            useMfenced = 0;
            mathml = mathml.replace(/<mtd><\/mtd>/g, "");
            debugGroup();
            return {
              mathml,
              details: {
                measurements: {
                  parse: t1e - t1s,
                  preprocess: t2e - t2s,
                  transform: t3e - t3s,
                  pretty: t4e - t4s
                },
                intermediates: {
                  parse: uast,
                  preprocess: puast,
                  transform: mast,
                  json: jsonParse
                }
              }
            };
          } catch (error) {
            debugLog(error);
            let strError = "";
            autoBuildUp = false;
            useMfenced = 0;
            debugGroup();
            return {
              //mathml: `<math class="unicodemath" xmlns="http://www.w3.org/1998/Math/MathML"><merror><mrow><mtext>⚠ [${escapeHTMLSpecialChars(unicodemath)}] ${escapeHTMLSpecialChars(strError)}</mtext></mrow></merror></math>`,
              mathml: `<span class="unicodemathml-error"><span class="unicodemathml-error-unicodemath">${escapeHTMLSpecialChars(unicodemath)}</span> <span class="unicodemathml-error-message">${escapeHTMLSpecialChars(strError)}</span></span>`,
              details: {
                intermediates: {
                  // Show what got defined
                  parse: uast,
                  // At least uast is defined
                  preprocess: puast,
                  transform: mast,
                  json: jsonParse
                }
              }
            };
          }
        }
        root.doublestruckChar = doublestruckChar;
        root.dump = dump;
        root.foldMathItalic = foldMathItalic;
        root.foldMathItalics = foldMathItalics;
        root.foldMathAlphanumeric = foldMathAlphanumeric;
        root.getPartialMatches = getPartialMatches;
        root.isFunctionName = isFunctionName;
        root.italicizeCharacter = italicizeCharacter;
        root.italicizeCharacters = italicizeCharacters;
        root.MathMLtoUnicodeMath = MathMLtoUnicodeMath;
        root.negs = negs;
        root.resolveCW = resolveCW;
        root.unicodemathml = unicodemathml2;
        root.getUnicodeMath = getUnicodeMath;
        root.controlWords = controlWords;
      })(globalThis);
      function checkConfig(config) {
        if (!ummlConfig)
          ummlConfig = defaultConfiguration;
        if (config) {
          for (const [key, val] of Object.entries(config))
            ummlConfig[key] = val;
        }
      }
      function convertUnicodeMathToMathML(uMath, config) {
        checkConfig(config);
        return unicodemathml(uMath, ummlConfig.displaystyle).mathml;
      }
      function convertUnicodeMathZonesToMathML(text, config) {
        checkConfig(config);
        let i = 0;
        let result = "";
        for (; i < text.length; i++) {
          let k = text.indexOf("\u2045", i);
          if (k == -1)
            break;
          if (text[k - 1] == "\\") {
            i = k;
            continue;
          }
          let n = text.indexOf("\u2046", k + 1);
          if (n == -1)
            break;
          result += text.substring(i, k);
          let displayStyle = !k || text[k - 1] == "\n";
          let t = unicodemathml(text.substring(k + 1, n), displayStyle);
          result += t.mathml;
          i = n;
        }
        return result + text.substring(i);
      }
      function pushAttr(token, mml, i) {
        let j = i;
        for (; j < mml.length && /[a-z]/.test(mml[j]); j++)
          ;
        if (j == i || mml[j] != "=" || mml[j + 1] != '"')
          return -1;
        j += 2;
        let k = j;
        for (; k < mml.length && mml[k] != '"'; k++)
          ;
        token.attrs.push([mml.substring(i, j - 2), mml.substring(j, k)]);
        return k + 1;
      }
      function pushToken(state, mml, i) {
        let nesting = 1;
        if (mml[i] == "/") {
          nesting = -1;
          i++;
        }
        let j = i;
        for (; j < mml.length && /[a-z]/.test(mml[j]); j++)
          ;
        if (j == i)
          return -1;
        let tag = mml.substring(i, j);
        if (nesting == 1) {
          const token = state.push(tag + "_open", tag, 1);
          for (i = j; i < mml.length; i++) {
            if (/[a-z]/.test(mml[i])) {
              if (!token.attrs)
                token.attrs = [];
              i = pushAttr(token, mml, i);
              if (i == -1)
                break;
            } else if (mml[i] == "/") {
              token.nesting = 0;
            } else if (mml[i] == ">") {
              return i + 1;
            }
          }
        } else {
          state.push(tag + "_close", tag, -1);
        }
        for (i = j; i < mml.length; i++) {
          if (mml[i] == ">") {
            return i + 1;
          }
        }
        return -1;
      }
      function unicodeMathToMd(state, silent) {
        const max = state.posMax;
        let start = state.pos;
        if (state.src[start] != "\u2045") {
          return false;
        }
        if (silent) {
          return false;
        }
        if (start + 2 >= max) {
          return false;
        }
        let display = false;
        if (!start || state.src[start - 1] == "\n") {
          display = true;
          state.md.inline.skipToken(state);
        }
        state.pos = start + 1;
        let found = false;
        while (state.pos < max) {
          if (state.src[state.pos] == "\u2046") {
            found = true;
            break;
          }
          state.md.inline.skipToken(state);
        }
        if (!found || start + 1 === state.pos) {
          state.pos = start;
          return false;
        }
        const content = state.src.slice(start + 1, state.pos);
        let config = display ? { displaystyle: display } : null;
        const mml = convertUnicodeMathToMathML(content, config);
        state.posMax = state.pos;
        state.pos = start + 1;
        let j = 0;
        for (let i = 0; i < mml.length; ) {
          if (mml[i] == "<") {
            if (i > j) {
              const token_t = state.push("text", "", 0);
              token_t.content = mml.substring(j, i);
            }
            i = pushToken(state, mml, i + 1);
            if (i == -1)
              return;
            j = i;
          } else {
            i++;
          }
        }
        state.pos = state.posMax + 1;
        state.posMax = max;
        return true;
      }
      function isTerminatorChar(ch) {
        return "#\n$%&*+-:<=>!@[\\]^_`{}~\u2045\u2046".includes(ch);
      }
      function ruleText(state, silent) {
        let pos = state.pos;
        while (pos < state.posMax && !isTerminatorChar(state.src[pos])) {
          pos++;
        }
        if (pos === state.pos) {
          return false;
        }
        if (!silent) {
          state.pending += state.src.slice(state.pos, pos);
        }
        state.pos = pos;
        return true;
      }
      module.exports = {
        convertUnicodeMathZonesToMathML,
        convertUnicodeMathToMathML,
        unicodeMathToMd,
        ruleText
      };
    }
  });
  return require_unicodemathml();
})();
