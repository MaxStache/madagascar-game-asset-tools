
❯ <ide_opened_file>The user opened the file /Users/max/Projects/madagascar/mada
  gascar-game-asset-tools/packages/tfbscript2/src/tfbscript2/referencereader.py
  in the IDE. This may or may not be related to the current
  task.</ide_opened_file>

❯ does @packages/tfbscript/src/tfbscript/reference.py  match
  void Script::ParamDesc::readRef(ParamDesc *this, uint *ref)

  {
    char srcName[256];
    char srcSubType[256];
    char srcTypeName[256];

    readUint32(ref);
    if (*ref == 0xffffffff) {
      return;
    }
    uint nameIdx = *ref >> 0xe;
    if (nameIdx <= 0x3fc0c) {

      NameEntry *src = tfb_scopes->tableBegin + nameIdx;

      bool isFindVariableTarget = false;
      if (tfb_parsingOp.BlockType() == 6) {
        isFindVariableTarget = tfb_parsingOp[2].flags == 0xffffffff;
      }

      int globalSymSlot = tfb_findGlobalSymbol(src->nameHash);

      if (isFindVariableTarget || globalSymSlot < 0) {
        splitTypedName(src->name, srcName, srcSubType, srcTypeName);
        src->uses = src->uses + 1;
        TFBTypeList *typeRegistry = tfb_getTypeRegistry();

        uint subTypeIdx = 0;
        bool subTypeFound = false;
        for (; subTypeIdx < len(typeRegistry); subTypeIdx++) {
          if (stricmp(srcSubType, typeRegistry[subTypeIdx]->GetTypeName()) ==
  0) {
            subTypeFound = true;
            break;
          }
        }

        if (subTypeFound) {
          if (stricmp(srcSubType, TFBType_ReferenceSet().GetTypeName()) == 0 ||
              stricmp(srcSubType, TFBType_UserReference().GetTypeName()) == 0)
  {

            uint typeIdx = 0;
            bool typeFound = false;
            for (; typeIdx < len(typeRegistry); typeIdx++) {
              if (stricmp(srcTypeName, typeRegistry[typeIdx]->GetTypeName()) ==
  0) {
                typeFound = true;
                break;
              }
            }

            if (typeFound) {
              OpCode_vtbl *valueType;
              if (typeRegistry[typeIdx] == TFBType_ValueInterface()) {
                valueType = TFBType_IntMeasurement();
              } else {
                valueType = typeRegistry[typeIdx];
              }

              bool isUserReference =
                  stricmp(srcSubType, TFBType_UserReference().GetTypeName()) ==
  0;

              if (isFindVariableTarget) {
                src->uses = src->uses - 1;
                (this->extra).valueType = (ScriptReference *)valueType;
                tfb_parsingOp[2].vtable = valueType;
                this->kind = (uint)(!isUserReference);
                tfb_parsingOp[2].flags = (uint)(!isUserReference);
                *ref = src->nameHash;
                return;
              }

              ScriptReference *refType = isUserReference
                                             ? TFBType_UserReference()
                                             : TFBType_ReferenceSet();
              int slot = refType->resolveOrDeclareSymbol(NULL, srcName,
  valueType);
            }
          } else {
            int slot = typeRegistry[subTypeIdx]->resolveOrDeclareSymbol(
                NULL, srcName, NULL);
          }
        }
      }
      /*else {

        /*if (GetSymbol(globalSymSlot) == (ScriptReference *)0x0) {
          src->uses = src->uses + 1;
        }
      }*/

      //*ref = (*ref & 0x3fff) | (slot << 14);
    }

    /*if (tfb_parsedRef == (ScriptReference *)0x0) {
      tfb_parsedRef = (ScriptReference *)GetRefType(tfb_currentScript, ref,
                                                      0xffffffffffffffff);
    }
    return;*/
  }
  behavior wise (in the cpp code commented out code still counts!!!!)
  ⎿  Read packages/tfbscript/src/tfbscript/reference.py (922 lines)

  Searched for 1 pattern, ran 1 shell command (ctrl+o to expand)

⏺ No, it only partly matches. The bit layout and the null check agree. The
  find-variable special case, the symbol resolution and remapping of the index,
  and the commented-out tfb_parsedRef capture have no counterpart in
  reference.py (packages/tfbscript/src/tfbscript/reference.py).

  What matches

  - Null: 0xffffffff returns straight away (reference.py:602
    (packages/tfbscript/src/tfbscript/reference.py#L602)).
  - Index: nameIdx = raw >> 14, and nameIdx <= 0x3fc0c is the same test as index
    < LOCAL_BASE (reference.py:622
    (packages/tfbscript/src/tfbscript/reference.py#L622)).
  - Which table: that range looks up tfb_scopes->tableBegin + nameIdx, the same
    entry as global_refs.get(index).
  - Higher indices: readRef leaves anything above 0x3fc0c untouched. Python
    splitting those into local and builtin is only decoding (on the C++ side
    that is GetRefType's job), so it doesn't conflict.

  What doesn't match

  1. The find-variable target is missing entirely. In C++, when the current op
  is block type 6 and op[2].flags == 0xffffffff:
  - *ref is replaced by src->nameHash, which throws away member, scope and sub.
  - The op's value type is set from the declared element type, and flags =
    !isUserReference (whether it's a set or a single value).
  - The global-symbol check is skipped, and the function returns before the
    remap and before tfb_parsedRef.

  Python reads op_find_variable.py:19
  (packages/tfbscript/src/tfbscript/opcodes/op_find_variable.py#L19) var_ref as
  an ordinary global reference. As a result:
  - [~found variable] resolves differently. It goes through
    producer.var_ref.get_final_type() (reference.py:880
    (packages/tfbscript/src/tfbscript/reference.py#L880)), which applies member,
    scope and sub. The C++ resolves to the bare declared type, with set-ness
    taken from the subtype.
  - A quirk can leak into the second operand. flags only changes from 0xffffffff
    once a set or user entry with a known type has been seen. If var_ref is a
    plain name::actor, the next operand (owner_ref) is also treated as the
    find-variable target. Python has no equivalent.

  2. The index remap is missing (commented code). *ref = (*ref & 0x3fff) | (slot
  << 14) rewrites a global's index from its position in the name table to the
  runtime symbol slot:
  - If the name is already a global symbol, the slot is globalSymSlot.
  - Otherwise it comes from resolveOrDeclareSymbol(name, valueType).

  Python keeps slot = index (the position in the name table). Two entries in the
  name table with the same name would end up in the same slot in C++ but stay
  separate in Python. Python's way is still correct for reading and writing the
  file, but it isn't the runtime identity. Also, in the branches where the
  subtype or type isn't found, slot is never assigned in the decompile, so the
  remapped value there is undefined in what you pasted.

  3. Type registry checks are missing.
  - The C++ compares the subtype and the type name case-insensitively (stricmp).
    Python compares exactly: category == "set", BINDINGS.get(type).
  - ValueInterface is turned into IntMeasurement in C++; Python does no such
    mapping.
  - In C++, an unknown subtype, or an unknown element type on a set or user
    entry, means nothing is declared. Python accepts any string as the type.
  - Whether splitTypedName handles 2-part names the same way as
    StringTableEntry.category/type (subtype is the last part, no type name)
    can't be checked from this snippet.

  4. The uses counter isn't tracked. C++ does src->uses++ on the declare path.
  That gives a net +1 on the find-variable path when the type is unknown, 0 when
  it's found. The commented else branch also adds +1 when the symbol exists but
  GetSymbol(slot) is NULL. Python has no use count.

  5. tfb_parsedRef is missing (commented code). The first reference in each op
  whose GetRefType isn't null (after the remap) is stored as tfb_parsedRef. Null
  refs and find-variable targets skip this. Nothing in Reference.read,
  payload.py:34 (packages/tfbscript/src/tfbscript/payload.py#L34) or the parser
  context records a "first parsed ref" for later operands to use.

  Minor: Python raises an error when fewer than 4 bytes remain; the C++ just
  calls readUint32.

  I can add the find-variable case (#1) next, since that's the one that changes
  what the tool outputs. The others only affect how things are modelled at
  runtime.

❯ <ide_selection>The user selected the lines 13 to 13 from
  /Users/max/Projects/madagascar/madagascar-game-asset-tools/packages/tfbscript
  2/src/tfbscript2/util.py:
  """

  This may or may not be related to the current task.</ide_selection>

❯ CPP is original and python is the rewrite, point out all my mistakes

  Searched for 2 patterns, ran 2 shell commands (ctrl+o to expand)

⏺ The rewrite is referencereader.py
  (packages/tfbscript2/src/tfbscript2/referencereader.py) (ParamDesc.ReadRef),
  not the old reference.py, so my last answer compared the wrong file. Here is
  what's wrong in the rewrite, most serious first.

  Bugs

  1. referencereader.py:40
     (packages/tfbscript2/src/tfbscript2/referencereader.py#L40): the null check
     is missing two Fs. ref == 0xFFFFFF is 24 bits; it should be 0xFFFFFFFF. As
     written, a real null ref doesn't return early. It decodes to index 0x3FFFF
     and falls through to the TFB_PARSED_REF_TYPE block. That can set the
     parsed-ref type from a null ref, which C++ never does because it returns
     first. You already have RefContstants.REF_NULL_WORD; use that.
  2. referencereader.py:131
     (packages/tfbscript2/src/tfbscript2/referencereader.py#L131): the wrong
     index into the registry. TFBTypeRegistry[idx] should be
     TFBTypeRegistry[subTypeIdx]. idx is the position in the name table, so you
     either get an IndexError or declare the symbol under an unrelated type.
  3. referencereader.py:96-97
     (packages/tfbscript2/src/tfbscript2/referencereader.py#L96-L97): the
     ValueInterface check is never true. In your port, TFBType_ValueInterface is
     a function, not a singleton like TFBType_ReferenceSet or
     TFBType_UserReference. Comparing a registry entry to the function object is
     always False, so the C++ ValueInterface → IntMeasurement mapping never
     happens. Compare against TFBType_ValueInterface() instead. This only works
     if that function returns the same object every time; if it builds a new one
     per call, make it cache one.
  4. referencereader.py:140
     (packages/tfbscript2/src/tfbscript2/referencereader.py#L140) can write -1
     as the index. If the subtype or type isn't found, nothing is declared and
     globalSymSlot stays at the -1 that TFBFindGlobalSymbol returned. ref.index
     = -1 then goes into GetRefType, and to_word() would mask it to 0x3FFFF,
     which is the SELF builtin. In C++, slot is never assigned on that path in
     the decompile, so check in Ghidra what it actually holds. Most likely the
     original copies globalSymSlot into slot up front, or leaves the index
     alone. This path is hit often right now, because most types (actor, camera,
     …) are still commented out in TypeRegistryInit.
  5. referencereader.py:53-55
     (packages/tfbscript2/src/tfbscript2/referencereader.py#L53-L55) and :119
     (packages/tfbscript2/src/tfbscript2/referencereader.py#L119): the
     find-variable branch is stubbed out. isFindVariableTarget is always False,
     so the branch never runs. When you enable it:
     - C++ checks flags == 0xffffffff, unsigned. Compare against 0xFFFFFFFF, not
       -1, unless you're sure the field is stored signed.
     - The body still needs porting: refCount -= 1, set self.valueType and
       self.kind = int(not isUserReference), set the op's value type and flags,
       set the ref to src.nameHash, and return. That return skips both the index
       remap and TFB_PARSED_REF_TYPE.
     - In this branch the return value is the name hash, not a FileScriptRef, so
       your return type has to allow for that.

  Not wrong, but noise

  6. referencereader.py:65
     (packages/tfbscript2/src/tfbscript2/referencereader.py#L65), :70
     (packages/tfbscript2/src/tfbscript2/referencereader.py#L70), :89
     (packages/tfbscript2/src/tfbscript2/referencereader.py#L89), :93
     (packages/tfbscript2/src/tfbscript2/referencereader.py#L93), :133
     (packages/tfbscript2/src/tfbscript2/referencereader.py#L133): the idx = ref
     lines. They aren't in the C++, they're never read afterwards, and they
     turn idx from an int into a FileScriptRef. That type confusion is probably
     how bug 2 got in. Delete them.
  7. referencereader.py:51
     (packages/tfbscript2/src/tfbscript2/referencereader.py#L51): a leftover
     debug print(src).
  8. The two len(TFBTypeRegistry) == 0 guards don't do anything. FindTypeIdx
     already returns None on an empty list.
  9. isUserReference is computed twice, once as isUserRef and again later.
     isRefSet is only used in the or.

  What's correct

  - idx < LOCAL_BASE and the name-table lookup via TFB_SCOPES[0].table[idx].
  - refCount += 1 placement, and the TFBGetSymbol(...) is None refcount in the
    else branch.
  - Case-insensitive type lookup: stricmp and FindTypeIdx.
  - Declaring the user and set symbols through
    refType.ResolveOrDeclareSymbol(None, srcName, valueType).
  - ref.index = globalSymSlot, which sits inside the globals if as in C++.
  - Setting TFB_PARSED_REF_TYPE only when it is still None.

  Bugs 1–3 are quick fixes; 4 needs a look at the original in Ghidra first.