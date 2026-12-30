import { Controller, Get, ParseIntPipe, Query, UseGuards } from '@nestjs/common';
import { AuthGuard } from '../auth/auth.guard';
import { ClassesService } from './classes.service';

@UseGuards(AuthGuard)
@Controller('classes')
export class ClassesController {
  constructor(private readonly classes: ClassesService) {}

  // page counts from 1
  @Get()
  list(@Query('page', new ParseIntPipe({ optional: true })) page?: number) {
    return this.classes.list(Math.max(1, page ?? 1));
  }
}
