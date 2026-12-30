import { Injectable } from '@nestjs/common';
import { PrismaService } from '../prisma.service';

const PER_PAGE = 20;

@Injectable()
export class ClassesService {
  constructor(private readonly prisma: PrismaService) {}

  // The classes that still have to begin, the first one first. page counts from 1.
  async list(page: number) {
    const where = { startsAt: { gt: new Date() } };
    const [rows, total] = await Promise.all([
      this.prisma.gymClass.findMany({
        where,
        orderBy: [{ startsAt: 'asc' }, { id: 'asc' }],
        skip: (page - 1) * PER_PAGE,
        take: PER_PAGE,
        include: { _count: { select: { bookings: true } } },
      }),
      this.prisma.gymClass.count({ where }),
    ]);
    return {
      pages: Math.ceil(total / PER_PAGE),
      classes: rows.map((row) => ({
        id: row.id,
        title: row.title,
        startsAt: row.startsAt,
        free: Math.max(0, row.places - row._count.bookings),
      })),
    };
  }
}
