void Script::ParamDesc::readRef(ParamDesc *this, uint *ref)

{
  ScriptReference_vtbl *pSVar1;
  bool isFindVariableTarget;
  OpCode *pOVar3;
  int globalSymSlot;
  TFBTypeList *typeRegistry;
  ScriptReference **ppSVar6;
  char *typeName;
  int iVar8;
  ScriptReference *pSVar9;
  OpCode_vtbl *valueType;
  uint idx;
  NameEntry *src;
  char acStack_3b0[256];
  char acStack_2b0[256];
  char acStack_1b0[256];
  ParamDesc *pPStack_b0;

  pPStack_b0 = this;
  readUint32(ref);
  if (*ref == 0xffffffff) {
    return;
  }
  idx = *ref >> 0xe;
  if (idx <= 0x3fc0c) {

    isFindVariableTarget = false;
    src = tfb_scopes->tableBegin + idx;

    if (tfb_parsingOp.BlockType() == 6) {
      isFindVariableTarget = tfb_parsingOp[2].flags == 0xffffffff;
    }

    globalSymSlot = tfb_findGlobalSymbol(src->nameHash);

    if ((isFindVariableTarget) || (globalSymSlot < 0)) {
      splitTypedName(src->name, acStack_3b0, acStack_2b0, acStack_1b0);
      idx = 0;
      src->uses = src->uses + 1;
      typeRegistry = tfb_getTypeRegistry();
      if ((int)typeRegistry->end - (int)typeRegistry->begin >> 2 == 0) {
        idx = *ref;
      } else {
        ppSVar6 = typeRegistry->begin;
        while (true) {
          const char *typeName = registry[idx]->GetTypeName();

          iVar8 = stricmp(acStack_2b0, typeName);
          if (iVar8 == 0)
            break;
          idx = idx + 1;
          if ((uint)((int)typeRegistry->end - (int)typeRegistry->begin >> 2) <=
              idx)
            break;
          ppSVar6 = typeRegistry->begin;
        }
        if (iVar8 != 0) {
          idx = *ref;
        } else {
          pSVar9 = TFBType_UserReference();
          typeName = pSVar9.GetTypeName()

                         iVar8 = stricmp(acStack_2b0, typeName);
          if (iVar8 != 0) {
            pSVar9 = TFBType_ReferenceSet();
            typeName = (*(pSVar9->vtable->GetTypeName).fn)(
                (NamedObject *)((int)&pSVar9->vtable +
                                (int)(pSVar9->vtable->GetTypeName).delta));
            iVar8 = stricmp(acStack_2b0, typeName);
          }
          if (iVar8 == 0) {
            ppSVar6 = typeRegistry->end;
            idx = 0;
            if ((int)ppSVar6 - (int)typeRegistry->begin >> 2 == 0) {
              idx = *ref;
            } else {
              ppSVar6 = typeRegistry->begin;
              while (true) {
                pSVar1 = ppSVar6[idx]->vtable;
                typeName = (*(pSVar1->GetTypeName).fn)(
                    (NamedObject *)((int)&ppSVar6[idx]->vtable +
                                    (int)(pSVar1->GetTypeName).delta));
                iVar8 = stricmp(acStack_1b0, typeName);
                if (iVar8 == 0)
                  break;
                idx = idx + 1;
                if ((uint)((int)typeRegistry->end - (int)typeRegistry->begin >>
                           2) <= idx)
                  break;
                ppSVar6 = typeRegistry->begin;
              }
              if (iVar8 != 0) {
                idx = *ref;
              } else {
                ppSVar6 = typeRegistry->begin;
                pSVar9 = TFBType_ValueInterface();
                if (ppSVar6[idx] == pSVar9) {
                  valueType = (OpCode_vtbl *)TFBType_IntMeasurement();
                } else {
                  valueType = (OpCode_vtbl *)typeRegistry->begin[idx];
                }
                pOVar3 = tfb_parsingOp;
                if (isFindVariableTarget) {
                  src->uses = src->uses + -1;
                  (pPStack_b0->extra).valueType = (ScriptReference *)valueType;
                  pOVar3[2].vtable = valueType;
                  pSVar9 = TFBType_UserReference();
                  typeName = (*(pSVar9->vtable->GetTypeName).fn)((
                      NamedObject *)((int)&pSVar9->vtable +
                                     (int)(pSVar9->vtable->GetTypeName).delta));
                  globalSymSlot = stricmp(acStack_2b0, typeName);
                  pPStack_b0->kind = (uint)(globalSymSlot != 0);
                  pOVar3[2].flags = (uint)(globalSymSlot != 0);
                  *ref = src->nameHash;
                  return;
                }
                pSVar9 = TFBType_UserReference();
                typeName = (*(pSVar9->vtable->GetTypeName).fn)(
                    (NamedObject *)((int)&pSVar9->vtable +
                                    (int)(pSVar9->vtable->GetTypeName).delta));
                globalSymSlot = stricmp(acStack_2b0, typeName);
                if (globalSymSlot == 0) {
                  pSVar9 = TFBType_UserReference();
                } else {
                  pSVar9 = TFBType_ReferenceSet();
                }
                globalSymSlot = ScriptReference::resolveOrDeclareSymbol(
                    pSVar9, (OpContext *)0x0, acStack_3b0,
                    (ScriptReference *)valueType);
                idx = *ref;
              }
            }
          } else {
            valueType = (OpCode_vtbl *)0x0;
            pSVar9 = typeRegistry->begin[idx];
            globalSymSlot = ScriptReference::resolveOrDeclareSymbol(
                pSVar9, (OpContext *)0x0, acStack_3b0,
                (ScriptReference *)valueType);
            idx = *ref;
          }
        }
      }
    }
    /*else {

      /*if (GetSymbol(globalSymSlot) == (ScriptReference *)0x0) {
        src->uses = src->uses + 1;
      }
      idx = *ref;
    }*/

    //*ref = (*ref & 0x3fff) | (slot << 14);
  }

  /*if (tfb_parsedRef == (ScriptReference *)0x0) {
    tfb_parsedRef = (ScriptReference *)TFBGetRefType(tfb_currentScript, ref,
                                                    0xffffffffffffffff);
  }
  return;*/
}