# Experiment Column Reordering Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add drag-to-reorder column headers to the Experiments table using `@dnd-kit` + TanStack's existing `columnOrder` state (already wired), with the feature opt-in via a `TableContent` prop so other DataViews are unaffected.

**Architecture:** `TableContent` gains an optional `enableColumnReordering` prop. When true, the header row is wrapped in a `DndContext` + `SortableContext`; each `TableColumnHeader` accepts drag props and renders a `GripVertical` handle. On drag end, `table.setColumnOrder()` is called with the reordered IDs — TanStack handles the rest. Column order is in-memory only (no backend persistence in this PR).

**Tech Stack:** `@dnd-kit/core`, `@dnd-kit/sortable`, existing TanStack `react-table` 8.20.5, lucide-react (`GripVertical` already available), TypeScript.

---

## Key files and their roles

| File | Role |
|------|------|
| `web/packages/common/package.json` | Add `@dnd-kit/core` + `@dnd-kit/sortable` |
| `web/packages/common/src/components/DataView/internal/TableColumnHeader.tsx` | Accept optional drag props; render drag handle icon |
| `web/packages/common/src/components/DataView/internal/TableContent.tsx` | Wrap header in DnD context when `enableColumnReordering` is true |
| `web/packages/studio/src/components/dataViews/ExperimentGroupDataView/index.tsx` | Opt in via `attributes.DataViewTableContent` |

## Critical context for subagents

- `columnOrder` state is already fully wired: `useDataViewState` → `useCustomReactTable` maps `onColumnOrderChange` and `columnOrder` state into `useReactTable`. Calling `table.setColumnOrder(newIds[])` is sufficient.
- `TableColumnHeader` receives a `header: Header<IntentionalAny, unknown>` prop. The `<th>` is rendered as `<TableHeaderCell>` from `@nvidia/foundations-react-core`. **`TableHeaderCell` is a `ForwardRefExoticComponent<HTMLTableCellElement>`** — `ref` forwarding is confirmed to work. The `ref`, `style` (transform), and aria `attributes` from `useSortable` must go on this `<th>`.
- The drag `listeners` must go on the drag handle element (the `GripVertical` icon), NOT on the sort button — otherwise clicking to sort triggers a drag.
- Pinned columns (`header.column.getIsPinned()` returns `'left'` or `'right'`) should not be draggable. Render no handle and exclude from `SortableContext items`.
- The `table` instance is available inside `TableContent` via `useInnerDataViewContext()`.
- The `GripVertical` icon is available from `lucide-react` (already installed).
- All 4 DnD packages are already installed in `@nemo/common`: `@dnd-kit/core`, `@dnd-kit/sortable`, `@dnd-kit/utilities` (provides `CSS.Translate`), `@dnd-kit/modifiers` (provides `restrictToHorizontalAxis`).
- Body cells also need DnD via a `DragAlongCell` pattern — without this the column header moves during drag but the data cells beneath stay frozen. See Task 3.
- `StudioDataView` already passes `attributes.DataViewTableContent` through to `<DataView.TableContent>` — so no changes to `StudioDataView` are needed.
- All commands must be run from `~/Repos/platform/web/` (the pnpm workspace root).

---

## Task 1: Install DnD packages

**Files:**
- Modify: `web/packages/common/package.json`

- [ ] **Step 1: Add packages**

Run from `~/Repos/platform/web/`:
```bash
pnpm add --filter @nemo/common @dnd-kit/core @dnd-kit/sortable
```

- [ ] **Step 2: Verify install**

```bash
cat packages/common/package.json | grep dnd-kit
```
Expected: both `@dnd-kit/core` and `@dnd-kit/sortable` appear in dependencies.

- [ ] **Step 3: Commit**

```bash
git add packages/common/package.json pnpm-lock.yaml
git commit -s -m "chore(studio): add @dnd-kit/core and @dnd-kit/sortable"
```

---

## Task 2: Add drag props to `TableColumnHeader`

**Files:**
- Modify: `web/packages/common/src/components/DataView/internal/TableColumnHeader.tsx`

- [ ] **Step 1: Add the `dragProps` interface and prop**

The interface currently is:
```ts
interface TableColumnHeaderProps extends ComponentProps<typeof TableHeaderCell> {
  automaticTitles?: boolean;
  header: Header<IntentionalAny, unknown>;
}
```

Add an optional `dragProps` field. The new interface:

```ts
import type { SyntheticListenerMap } from '@dnd-kit/core/dist/hooks/utilities';
import type { Transform } from '@dnd-kit/utilities';

interface DragProps {
  setNodeRef: (node: HTMLElement | null) => void;
  style: { transform: string | undefined; transition: string | undefined };
  attributes: Record<string, unknown>;
  listeners: SyntheticListenerMap | undefined;
  isDragging: boolean;
}

interface TableColumnHeaderProps extends ComponentProps<typeof TableHeaderCell> {
  automaticTitles?: boolean;
  header: Header<IntentionalAny, unknown>;
  dragProps?: DragProps;
}
```

NOTE: The `@dnd-kit` type imports can be fragile across versions. If the exact import path breaks, use inline types:
```ts
interface DragProps {
  setNodeRef: (node: HTMLElement | null) => void;
  style: React.CSSProperties;
  attributes: Record<string, unknown>;
  listeners: Record<string, unknown> | undefined;
  isDragging: boolean;
}
```

- [ ] **Step 2: Add `GripVertical` import and apply drag props in render**

Add `GripVertical` to the lucide-react import (it's already installed):
```ts
import { ArrowUp, ArrowUpDown, GripVertical } from 'lucide-react';
```

Update the `TableColumnHeader` function signature to accept `dragProps`:
```ts
export function TableColumnHeader({
  automaticTitles,
  className,
  dragProps,
  header,
  ...props
}: TableColumnHeaderProps): JSX.Element {
```

Apply `setNodeRef`, `style`, and `attributes` to `<TableHeaderCell>`. Add the drag handle before `<TableHeaderControlCell>`. The rendered output should look like:

```tsx
  return (
    <TableHeaderCell
      ref={dragProps?.setNodeRef}
      align={headerMeta?.headerAlignment ?? headerMeta?.alignment}
      className={classnames(
        className,
        'group',
        dragProps?.isDragging && 'opacity-50',
        'data-[pinned]:sticky data-[pinned]:z-10',
        '[&>.data-view-header-control]:-mx-[var(--table-cell-inline-padding)] [&>.data-view-header-control]:-my-[var(--table-cell-block-padding)]',
        '[&>.data-view-header-control]:max-w-[calc(100%+var(--table-cell-inline-padding)*2-4px)]'
      )}
      colSpan={header.column.columns.length > 1 ? header.column.columns.length : undefined}
      data-pinned={header.column.getIsPinned() || undefined}
      id={getHeaderId(header.id)}
      title={automaticTitles ? childrenToText(children as ReactNode) || undefined : undefined}
      style={dragProps?.style}
      {...(dragProps?.attributes ?? {})}
      {...props}
    >
      {dragProps?.listeners && (
        <button
          className="cursor-grab active:cursor-grabbing p-0.5 text-secondary hover:text-primary focus:outline-none"
          aria-label="Drag to reorder column"
          {...dragProps.listeners}
        >
          <GripVertical size={14} />
        </button>
      )}
      <TableHeaderControlCell
        disabled={isDataViewLoadingState || isDataViewErrorState}
        header={header}
      >
        {children as ReactNode}
      </TableHeaderControlCell>
      {!(isDataViewLoadingState || isDataViewErrorState) && header.column.getCanResize() && (
        <ColumnResizerHandle
          className="absolute top-0 right-0 z-10 group-hover:opacity-100"
          header={header}
        />
      )}
    </TableHeaderCell>
  );
```

Note: `TableHeaderCell` is confirmed as `ForwardRefExoticComponent<HTMLTableCellElement>` — `ref={dragProps?.setNodeRef}` works without a workaround. The `style` prop is also accepted via `ComponentPropsWithRef<"th">`.

- [ ] **Step 3: Verify types pass**

```bash
cd ~/Repos/platform/web && npm run typecheck 2>&1 | grep -i "TableColumnHeader\|dragProps\|dnd"
```
Expected: no errors related to these files.

- [ ] **Step 4: Commit**

```bash
git add packages/common/src/components/DataView/internal/TableColumnHeader.tsx
git commit -s -m "feat(studio): add drag handle support to TableColumnHeader"
```

---

## Task 3: Add DnD context to `TableContent`

**Files:**
- Modify: `web/packages/common/src/components/DataView/internal/TableContent.tsx`

**Critical context from the official TanStack column-dnd demo:**
- `DndContext` wraps the **entire table** (both `<thead>` and `<tbody>`), not just the header.
- Body cells also need `useSortable` via a `DragAlongCell` pattern — otherwise the header moves during drag but the column data stays frozen.
- Use `CSS.Translate.toString(transform)` from `@dnd-kit/utilities` (not manual `translate3d`) — this avoids squishing columns.
- Use `closestCenter` collision algorithm and `restrictToHorizontalAxis` modifier.
- Use `MouseSensor` + `TouchSensor` + `KeyboardSensor` (3 sensors, not just `PointerSensor`) for full accessibility.
- `SortableContext items` should be `columnOrder` — the full ordered list of all column IDs.

- [ ] **Step 1: Add `enableColumnReordering` prop to `TableContentProps`**

The current `TableContentProps` interface:
```ts
export interface TableContentProps
  extends TableRootProps, Pick<StatusResultProps, 'renderEmptyState' | 'renderErrorState'> {
  rowLimit?: number;
  stickyTableHeader?: boolean;
  slotStatusResult?: ReactNode;
  virtualizer?: Virtualizer<HTMLDivElement, Element>;
}
```

Add the prop:
```ts
export interface TableContentProps
  extends TableRootProps, Pick<StatusResultProps, 'renderEmptyState' | 'renderErrorState'> {
  rowLimit?: number;
  stickyTableHeader?: boolean;
  slotStatusResult?: ReactNode;
  virtualizer?: Virtualizer<HTMLDivElement, Element>;
  /** When true, column headers become draggable for reordering. Pinned columns are excluded. */
  enableColumnReordering?: boolean;
}
```

Also add `enableColumnReordering = false` to the destructured props in the `TableContent` forwardRef function signature.

- [ ] **Step 2: Add DnD imports**

Add to the imports at the top of `TableContent.tsx`:
```ts
import {
  closestCenter,
  DndContext,
  type DragEndEvent,
  KeyboardSensor,
  MouseSensor,
  TouchSensor,
  useSensor,
  useSensors,
} from '@dnd-kit/core';
import { restrictToHorizontalAxis } from '@dnd-kit/modifiers';
import { arrayMove, horizontalListSortingStrategy, SortableContext, useSortable } from '@dnd-kit/sortable';
import { CSS } from '@dnd-kit/utilities';
```

- [ ] **Step 3: Create `DraggableColumnHeader` and `DragAlongCell` components**

Add both components near the bottom of `TableContent.tsx`, after the existing helper components. These mirror the official TanStack column-dnd example pattern.

```tsx
// --- Column DnD: draggable header cell ---

interface DraggableColumnHeaderProps {
  automaticTitles: boolean;
  header: import('@tanstack/react-table').Header<IntentionalAny, unknown>;
  cellStyle?: React.CSSProperties;
  className?: string;
}

function DraggableColumnHeader({ automaticTitles, header, cellStyle, className }: DraggableColumnHeaderProps) {
  const { attributes, isDragging, listeners, setNodeRef, transform, transition } = useSortable({
    id: header.column.id,
  });

  const style: React.CSSProperties = {
    opacity: isDragging ? 0.8 : 1,
    position: 'relative',
    transform: CSS.Translate.toString(transform), // Translate (not Transform) avoids column squishing
    transition: 'width transform 0.2s ease-in-out',
    zIndex: isDragging ? 1 : 0,
    ...cellStyle,
  };

  return (
    <TableColumnHeader
      ref={setNodeRef}
      automaticTitles={automaticTitles}
      header={header}
      className={className}
      style={style}
      dragProps={{ attributes, listeners, isDragging }}
    />
  );
}

// --- Column DnD: body cell that moves with the dragged column ---

interface DragAlongCellProps {
  cell: import('@tanstack/react-table').Cell<IntentionalAny, unknown>;
}

function DragAlongCell({ cell }: DragAlongCellProps) {
  const { isDragging, setNodeRef, transform } = useSortable({
    id: cell.column.id,
  });

  const style: React.CSSProperties = {
    opacity: isDragging ? 0.8 : 1,
    position: 'relative',
    transform: CSS.Translate.toString(transform),
    transition: 'width transform 0.2s ease-in-out',
    zIndex: isDragging ? 1 : 0,
  };

  return (
    <TableDataCell ref={setNodeRef} style={style}>
      {flexRender(cell.column.columnDef.cell, cell.getContext())}
    </TableDataCell>
  );
}
```

NOTE: `TableDataCell` is already imported at the top of `TableContent.tsx` from `@nvidia/foundations-react-core`. Confirm it also forwards refs (check its type declaration the same way we confirmed `TableHeaderCell`). If it doesn't forward refs, wrap the content in a `<td ref={setNodeRef} style={style}>` instead. `flexRender` is also already imported.

NOTE on `dragProps`: simplified compared to Task 2's interface — `setNodeRef` is now passed directly as `ref` on `TableColumnHeader` (via forwardRef), so it no longer goes through `dragProps`. Update the `DragProps` interface in `TableColumnHeader.tsx` accordingly if needed: remove `setNodeRef` from `DragProps` and instead forward the ref properly. The simplest path: make `TableColumnHeader` accept a standard `ref` (it already extends `ComponentProps<typeof TableHeaderCell>` which includes `RefAttributes`) and pass `ref={setNodeRef}` directly as a prop alongside `dragProps`.

- [ ] **Step 4: Add sensors, handleDragEnd, and DndContext wrapping**

Inside the `TableContent` forwardRef function body, after the existing state/context reads, add:

```tsx
// Derive current column order for SortableContext. When columnOrder state is empty,
// TanStack uses definition order — fall back to getVisibleLeafColumns() to match.
const columnOrder = table.getState().columnOrder.length
  ? table.getState().columnOrder
  : table.getVisibleLeafColumns().map((c) => c.id);

const sensors = useSensors(
  useSensor(MouseSensor, {}),
  useSensor(TouchSensor, {}),
  useSensor(KeyboardSensor, {})
);

const handleDragEnd = useCallback(
  (event: DragEndEvent) => {
    const { active, over } = event;
    if (!active || !over || active.id === over.id) return;
    const currentOrder = table.getState().columnOrder.length
      ? table.getState().columnOrder
      : table.getVisibleLeafColumns().map((c) => c.id);
    const oldIndex = currentOrder.indexOf(active.id as string);
    const newIndex = currentOrder.indexOf(over.id as string);
    if (oldIndex === -1 || newIndex === -1) return;
    table.setColumnOrder(arrayMove(currentOrder, oldIndex, newIndex));
  },
  [table]
);
```

- [ ] **Step 5: Wrap table in DndContext when enabled, update header and body rendering**

The current `return` in `TableContent` renders a `<div>` containing `<TableRoot>`. When `enableColumnReordering` is true, wrap the **entire `<div>`** (or just `<TableRoot>`) in `<DndContext>`.

Header rendering — replace the header `map` with a `SortableContext`-wrapped version:

```tsx
<TableHead className={classnames(stickyTableHeader && 'sticky top-0 z-10')}>
  {table.getHeaderGroups().map((headerGroup) => (
    <TableRow key={headerGroup.id}>
      <SortableContext items={columnOrder} strategy={horizontalListSortingStrategy}>
        {headerGroup.headers.map((header) => {
          const isPinned = !!header.column.getIsPinned();
          const cellStyle = getCellStyle({ column: header.column, disableAutoSizing: !!virtualizer });
          const className = classnames(
            'relative',
            header.column.getIsLastColumn('left') && 'shadow-[inset_-4px_0_4px_-4px_var(--color-gray-400)]',
            header.column.getIsFirstColumn('right') && 'shadow-[inset_4px_0_4px_-4px_var(--color-gray-400)]'
          );
          return isPinned ? (
            <TableColumnHeader
              key={header.id}
              automaticTitles={autoCellTooltips}
              className={className}
              header={header}
              style={cellStyle}
            />
          ) : (
            <DraggableColumnHeader
              key={header.id}
              automaticTitles={autoCellTooltips}
              className={className}
              header={header}
              cellStyle={cellStyle}
            />
          );
        })}
      </SortableContext>
    </TableRow>
  ))}
</TableHead>
```

Body rendering — the body is rendered via `<TableBody table={table} ...>`. To apply `DragAlongCell` to body cells, you need to modify `InnerTableBody` or the cell rendering within it. Look at how `InnerTableBody` renders cells (around line 176–274 of `TableContent.tsx`). The existing body renders `<TableDataCell>` for each cell. When `enableColumnReordering` is true, pass a flag down so cells render as `<DragAlongCell>` instead.

The cleanest approach: add an `enableColumnReordering` prop to `TableBody` / `InnerTableBody` and conditionally render `<DragAlongCell cell={cell} />` in place of the standard `<TableDataCell>`. Read lines 176–274 of `TableContent.tsx` first to understand the exact cell render path before writing the code.

Wrap the full return with `DndContext` only when `enableColumnReordering` is true:

```tsx
const tableContent = (
  <div className="min-h-fit w-full overflow-auto">
    <TableRoot ...>
      <TableHead>...</TableHead>  {/* updated above */}
      {!isDataViewEmptyState && !isDataViewErrorState && (
        <TableBody table={table} virtualizer={virtualizer} rowLimit={rowLimit} enableColumnReordering={enableColumnReordering} />
      )}
    </TableRoot>
    {slotStatusResult ?? <StatusResult ... />}
  </div>
);

return enableColumnReordering ? (
  <DndContext
    collisionDetection={closestCenter}
    modifiers={[restrictToHorizontalAxis]}
    onDragEnd={handleDragEnd}
    sensors={sensors}
  >
    {tableContent}
  </DndContext>
) : tableContent;
```

- [ ] **Step 6: Type check**

```bash
cd ~/Repos/platform/web && npm run typecheck 2>&1 | grep -E "TableContent|DraggableColumn|DragAlong|dnd"
```
Expected: no errors.

- [ ] **Step 7: Commit**

```bash
git add packages/common/src/components/DataView/internal/TableContent.tsx
git commit -s -m "feat(studio): add enableColumnReordering to TableContent"
```

---


## Task 4: Enable column reordering in `ExperimentGroupDataView`

**Files:**
- Modify: `web/packages/studio/src/components/dataViews/ExperimentGroupDataView/index.tsx`

- [ ] **Step 1: Find the `StudioDataView` usage and add the attribute**

In `ExperimentGroupDataView`, the `<StudioDataView>` component is used. It accepts an `attributes` prop including `DataViewTableContent`. Add `enableColumnReordering: true` to it.

Find the existing `<StudioDataView` usage in the file (around line 400+). It may or may not already have an `attributes` prop. Add or extend it:

```tsx
<StudioDataView
  // ... existing props ...
  attributes={{
    // ... any existing DataViewRoot/DataViewPagination attributes ...
    DataViewTableContent: {
      enableColumnReordering: true,
      // ... any existing DataViewTableContent attributes ...
    },
  }}
>
```

If `attributes` doesn't already exist on the component, add it. If it does exist, merge `DataViewTableContent: { enableColumnReordering: true }` into the existing object.

- [ ] **Step 2: Type check**

```bash
cd ~/Repos/platform/web && npm run typecheck 2>&1 | grep -i "ExperimentGroupDataView\|enableColumn"
```
Expected: no errors.

- [ ] **Step 3: Lint**

```bash
cd ~/Repos/platform/web && npm run lint -- packages/studio/src/components/dataViews/ExperimentGroupDataView/index.tsx 2>&1 | tail -20
```
Expected: no errors.

- [ ] **Step 4: Commit**

```bash
git add packages/studio/src/components/dataViews/ExperimentGroupDataView/index.tsx
git commit -s -m "feat(studio): enable column drag reordering on experiments table [ASE-384]"
```

---

## Task 5: Final type check and lint sweep

**Files:** All modified files.

- [ ] **Step 1: Full type check**

```bash
cd ~/Repos/platform/web && npm run typecheck 2>&1 | tail -30
```
Expected: exit 0, no errors.

- [ ] **Step 2: Lint all modified files**

```bash
cd ~/Repos/platform/web && npm run lint -- \
  packages/common/src/components/DataView/internal/TableColumnHeader.tsx \
  packages/common/src/components/DataView/internal/TableContent.tsx \
  packages/studio/src/components/dataViews/ExperimentGroupDataView/index.tsx \
  2>&1 | tail -20
```
Expected: no errors.

- [ ] **Step 3: Run existing DataView tests to confirm nothing regressed**

```bash
cd ~/Repos/platform/web && uv run pytest 2>/dev/null || npm run test -- --run packages/common/src/components/DataView 2>&1 | tail -40
```

If the test runner for web is Vitest:
```bash
cd ~/Repos/platform/web && npx vitest run packages/common/src/components/DataView 2>&1 | tail -40
```
Expected: all passing.

- [ ] **Step 4: Verify no changes to non-experiment DataViews**

Check that the `enableColumnReordering` prop is only set in `ExperimentGroupDataView` and nowhere else:
```bash
grep -r "enableColumnReordering" ~/Repos/platform/web/packages/studio/src --include="*.tsx" --include="*.ts"
```
Expected: only `ExperimentGroupDataView/index.tsx`.

---

## Manual verification (for Nathan after implementation)

1. Navigate to an experiment group with multiple experiments.
2. Hover over a non-pinned column header — a `⠿` grip icon should appear.
3. Drag a column header left or right — columns should reorder in real time.
4. Release — the column stays in the new position.
5. The pinned "Pin" column (leftmost) should have no drag handle and should not move.
6. Sorting still works: click a sortable column header label → rows sort. It should not trigger a drag.
7. Column visibility (Edit Columns) still works.
8. Refresh the page → column order resets to default (no persistence yet, by design).
