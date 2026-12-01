ScriptReference *tfb_getRefType(OpContext *script, uint *ref, int mode)

{
  int exposeCount[4];

  uint index = *ref->index;
  uint scope = *ref->scope;

  ScriptReference *type;
  int pronounKind;

  switch (index) {
  case 0x3fffa:
    type = (ScriptReference *)FUN_00129798(script, 6);
    break;
  case 0x3fffb:
    type = TFBType_ScriptActor();
    break;
  case 0x3fffc:
    pronounKind = 3;
    break;
  case 0x3fffd:
    pronounKind = 0x65;
    break;
  case 0x3fffe:
    pronounKind = 0;
    break;
  case 0x3ffff:
    pronounKind = 2;
    break;
  default:
    type = TFBGetSymbol(index) break;
  }

  if (index >= 0x3fffc) {
    type = (ScriptReference *)FUN_00129798(script, pronounKind);
  } else if (index != 0x3fffb) {
    if (type == NULL) {
      return NULL;
    }

    if ((type->GetType() == TFBType_UserReference()) &&
        ((*ref->member) == 0 && scope != 0)) {
      scope = 0;
    }
  }

  if (type == NULL) {
    return NULL;
  }
  
  if ((*ref->member) != 0) {
    exposes = type->GetExposes(exposeCount);
    type = &exposes[(*ref >> 6 & 0xfc) - 1];
  }

  if (mode == 0x65) {
    type = type->GetBaseType()->GetType();
  } else if (mode != 3) {
    if ((scope != 0) || ((*ref->sub) != 0)) {
      if (type->GetType() == TFBType_ReferenceSet()) {
        type = type->GetBaseType();
      }
      if ((type != NULL) && ((*ref->sub) != 0)) {
        if ((type->GetType() != TFBType_ReferenceSet()) && (scope == 0) &&
            ((*ref->member) == 0)) {
          type = type->GetBaseType()->GetExposes(exposeCount);
        } else {
          type = type->GetExposes(exposeCount);
        }
        index = *ref;
        type = type + ((index & 0x3f) - 1);
      }
    }
  }

  if ((type->GetType() == TFBType_UserReference()) && (mode != 6)) {
    type = type->GetBaseType();
  }
  return type;
}