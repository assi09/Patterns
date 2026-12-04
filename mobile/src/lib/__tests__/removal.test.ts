import { removalAddress, removalConfirm } from '../removal';

describe('removing someone who left', () => {
  it('compares addresses as the backend does: trimmed and in lower case', () => {
    expect(removalAddress('  Name.Surname@Company.COM ')).toBe('name.surname@company.com');
  });

  it('refuses what is not an address', () => {
    for (const text of ['', '   ', 'name', 'name@', '@company.com', 'two words@x.co', 'a@b']) {
      expect(removalAddress(text)).toBeNull();
    }
  });

  it('says before confirming that the answer will not tell who was in the team', () => {
    expect(removalConfirm('a@b.co', 'Design')).toBe(
      'Remove a@b.co from Design? You will see the same answer whether or not they were in it.',
    );
  });
});
