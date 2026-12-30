import { Body, Controller, Delete, Get, Param, ParseUUIDPipe, Patch, Post, Query, UseGuards } from '@nestjs/common';
import { PartialType } from '@nestjs/mapped-types';
import { IsEnum, IsInt, IsString, Max, MaxLength, Min } from 'class-validator';
import { BookKind } from '@prisma/client';
import { AuthGuard } from '../auth/auth.guard';
import { BooksService } from './books.service';

export class CreateBookDto {
  @IsString()
  @MaxLength(80)
  title: string;

  @IsEnum(BookKind)
  kind: BookKind;

  @IsInt()
  @Min(1450)
  @Max(2100)
  year: number;
}

export class UpdateBookDto extends PartialType(CreateBookDto) {}

@UseGuards(AuthGuard)
@Controller('books')
export class BooksController {
  constructor(private readonly books: BooksService) {}

  @Get()
  findAll() {
    return this.books.findAll();
  }

  // Must stay above ':id'
  @Get('copies')
  copies(@Query('bookId', ParseUUIDPipe) bookId: string) {
    return this.books.copies(bookId);
  }

  @Get(':id')
  findOne(@Param('id', ParseUUIDPipe) id: string) {
    return this.books.findOne(id);
  }

  @Post()
  create(@Body() dto: CreateBookDto) {
    return this.books.create(dto);
  }

  @Patch(':id')
  update(@Param('id', ParseUUIDPipe) id: string, @Body() dto: UpdateBookDto) {
    return this.books.update(id, dto);
  }

  @Delete(':id')
  remove(@Param('id', ParseUUIDPipe) id: string) {
    return this.books.remove(id);
  }
}
