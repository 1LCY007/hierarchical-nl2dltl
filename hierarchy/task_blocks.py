"""Manager TaskBlock contract extracted from OpenGRAIL."""

from dataclasses import dataclass

class SchemaError(ValueError):
    """Raised when a Manager/Group payload does not match the benchmark schema."""


@dataclass(frozen=True)
class TaskBlock:
    """One unit of task understanding emitted by the Manager stage."""

    block_id: str
    description: str
    required_areas: tuple[str, ...] = ()
    depends_on: tuple[str, ...] = ()
    items: tuple[str, ...] = ()
    actions: tuple[str, ...] = ()
    locations: tuple[str, ...] = ()
    goal: str | None = None
    objects: tuple[str, ...] | None = None
    missing_fields: tuple[str, ...] = ()

    def to_dict(self) -> dict:
        data = {
            "block_id": self.block_id,
            "description": self.description,
            "required_areas": list(self.required_areas),
            "depends_on": list(self.depends_on),
            "items": list(self.items),
            "actions": list(self.actions),
            "locations": list(self.locations),
        }
        if self.goal is not None:
            data["goal"] = self.goal
        if self.objects is not None:
            data["objects"] = list(self.objects)
        return {key: value for key, value in data.items() if key not in self.missing_fields}


def _require_str(raw: dict, key: str, where: str) -> str:
    value = raw.get(key)
    if not isinstance(value, str) or not value.strip():
        raise SchemaError(f"{where}: missing or empty {key!r}")
    return value.strip()


def _as_str_list(value, key: str, where: str) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, list):
        raise SchemaError(f"{where}: {key!r} must be a list")
    out: list[str] = []
    for item in value:
        if not isinstance(item, str) or not item.strip():
            raise SchemaError(f"{where}: {key!r} entries must be non-empty strings")
        out.append(item.strip())
    return tuple(out)


def _flatten_task_blocks(raw: list) -> list:
    """把模型偶尔多包一层的 task_blocks 还原成扁平列表。

    实测 deepseek-flash 在复杂场景（gathering）会多写一个占位元素，例如
    ``{"task_blocks": []}`` 或 ``{"task_blocks_placeholder": null}``，
    夹在正常块之间。这类元素既没有 ``block_id`` 也不是任务块，直接丢弃；
    若里面确实装着块列表，则展开。其它不含 ``block_id`` 的元素原样保留，
    让后续校验照常报错（不做无依据的"修补"）。
    """
    flat: list = []
    for item in raw:
        if not isinstance(item, dict) or item.get("block_id"):
            flat.append(item)
            continue
        nested = None
        for key, value in item.items():
            if isinstance(value, list) and value and all(isinstance(v, dict) for v in value):
                nested = value
                break
            if isinstance(value, dict) and ("block_id" in value or "description" in value):
                nested = [value]
                break
        if nested is None:
            # 空列表 / null 之类的占位元素：丢弃
            if all(v in (None, [], {}, "") for v in item.values()):
                continue
            flat.append(item)
            continue
        flat.extend(nested)
    return flat


def parse_task_blocks(data, *, area_ids: set[str], enriched: bool = False) -> list[TaskBlock]:
    """Parse ``{"task_blocks": [...]}`` emitted by the Manager stage.

    中文：只校验结构与非空，不要求任务块覆盖所有区域；区域必须是场景合法
    area_id，避免模型编造区域。
    """
    raw = data.get("task_blocks") if isinstance(data, dict) else data
    if not isinstance(raw, list) or not raw:
        raise SchemaError("task_blocks must be a non-empty list")
    raw = _flatten_task_blocks(raw)
    if not raw:
        raise SchemaError("task_blocks must be a non-empty list")
    blocks: list[TaskBlock] = []
    known: set[str] = {
        item["block_id"].strip()
        for item in raw
        if isinstance(item, dict) and isinstance(item.get("block_id"), str)
    }
    seen: set[str] = set()
    for item in raw:
        if not isinstance(item, dict):
            raise SchemaError("task_blocks entries must be objects")
        block_id = _require_str(item, "block_id", "task_block")
        if block_id in seen:
            raise SchemaError(f"duplicate block_id {block_id!r}")
        seen.add(block_id)
        areas = _as_str_list(item.get("required_areas"), "required_areas", block_id)
        unknown = [a for a in areas if a not in area_ids]
        if unknown:
            raise SchemaError(
                f"task block {block_id}: unknown area id(s) {unknown}")
        deps = _as_str_list(item.get("depends_on"), "depends_on", block_id)
        unknown_deps = [d for d in deps if d not in known]
        if unknown_deps:
            raise SchemaError(
                f"task block {block_id}: unknown block dependency(ies) {unknown_deps}")
        if block_id in deps:
            raise SchemaError(f"task block {block_id}: depends on itself")
        goal = item.get("goal") if enriched else None
        if goal is not None and not isinstance(goal, str):
            raise SchemaError(f"{block_id}: goal must be text")
        optional_lists = ("items", "actions", "locations", "required_areas", "depends_on")
        blocks.append(TaskBlock(
            block_id=block_id,
            description=_require_str(item, "description", block_id),
            required_areas=areas,
            depends_on=deps,
            items=_as_str_list(item.get("items"), "items", block_id),
            actions=_as_str_list(item.get("actions"), "actions", block_id),
            locations=_as_str_list(item.get("locations"), "locations", block_id),
            goal=goal.strip() if goal else None,
            objects=(_as_str_list(item["objects"], "objects", block_id)
                     if enriched and item.get("objects") is not None else None),
            missing_fields=(tuple(k for k in optional_lists if item.get(k) is None)
                            if enriched else ()),
        ))
    return blocks
