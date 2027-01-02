import { describe, expect, it } from 'vitest';
import { pick } from './pick';
import { edgeInSight, placesOf, REST, type Pose } from './stance';

const still = { x: 0, y: 0 };
const at = (pose: Partial<Pose>, x: number, y = 0) => {
  const box = { ...REST, ...pose };
  return pick(placesOf(box, still), x, y, box.door === 0 && edgeInSight(box.turn));
};

describe('pick', () => {
  it('finds the lid in front and the back from behind', () => {
    expect(at({}, 0)).toBe('lid');
    expect(at({ turn: Math.PI }, 0)).toBe('back');
    expect(at({}, 1.5)).toBeNull();
  });

  it('offers the edge only when it faces the user', () => {
    expect(at({ turn: -1.2 }, 0.45)).toBe('edge');
    expect(at({ turn: 1.2 }, 0.45)).not.toBe('edge');
    expect(at({}, 1.05)).toBe('lid');
  });

  it('reaches the disc once the lid is open', () => {
    expect(at({ door: 2.62 }, 0.3)).toBe('disc');
    expect(at({ door: 2.62, held: 1 }, 0.8)).toBe('disc');
  });
});
