import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { TBody, TD, TH, THead, TR, Table } from './Table';

function SampleTable({ onSort }: { onSort?: () => void }) {
  return (
    <Table>
      <THead>
        <TR>
          <TH sortable sortDirection="asc" onSort={onSort}>
            Name
          </TH>
          <TH align="right">Days open</TH>
        </TR>
      </THead>
      <TBody>
        <TR selected>
          <TD>Ananya Rao</TD>
          <TD align="right">3</TD>
        </TR>
      </TBody>
    </Table>
  );
}

describe('Table', () => {
  it('renders a dense, semantic table with aligned numeric cells', () => {
    render(<SampleTable />);

    expect(screen.getByRole('table')).toBeInTheDocument();
    expect(screen.getByRole('columnheader', { name: 'Name' })).toBeInTheDocument();
    expect(screen.getByRole('cell', { name: '3' })).toHaveClass('text-right');
    expect(screen.getByRole('cell', { name: 'Ananya Rao' })).toBeInTheDocument();
  });

  it('exposes sort state and calls the sort handler', async () => {
    const onSort = vi.fn();
    render(<SampleTable onSort={onSort} />);

    const header = screen.getByRole('columnheader', { name: 'Name' });
    expect(header).toHaveAttribute('aria-sort', 'ascending');

    await userEvent.click(screen.getByRole('button', { name: 'Name' }));
    expect(onSort).toHaveBeenCalledOnce();
  });

  it('marks selected rows for assistive technology', () => {
    render(<SampleTable />);
    const row = screen.getByRole('row', { name: /Ananya Rao/ });
    expect(row).toHaveAttribute('aria-selected', 'true');
  });
});
